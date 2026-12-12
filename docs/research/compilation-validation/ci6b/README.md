# CI.6b guest process qualification

**Ready for contract review on draft [PR #106](https://github.com/RecastIR/forge/pull/106).**
Implementation commit `08b7cb87d52129e423d3bb383c58f583c8d4fb3f` splits the
native Python test. [The proposed objects and transitions](proposal.json)
are separate review material. All 401 stored objects and both qualification
JSON files are unchanged. The live gate still sees 29 stale source bindings.
No fresh macOS qualification, CI.6c allocation, workflow retry, merge, extra
diagnostic campaign or A1.2 run was performed.

## Execution and admission

| CTest entry | Methods | Subtests | Batches | Required calls | Products | Guest occurrences | Target / timeout |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `guest_process` | 27 | 162 | 64 | 623 | 146 | 424 | 75 / 95 s |
| `guest_process_managed` | 1 | 88 | 29 | 281 | 58 | 206 | 50 / 65 s |
| Dev or Sanitize | 28 | 250 | 93 | 904 | 204 | 630 | 125 / 160 s |

The [reviewed inventory](../../../../tests/integration/process-inventory.json)
binds ordered subtest parameters, batch inputs and modes, case IDs, call
phases, tools, PE basenames, deadlines, occurrence counts, exit statuses
and reference IDs. The original [CI.6a traces](../ci6/validation.md) include
two incidental host queries in managed, bringing its observed total to 283.
The required sequence excludes incidental `uname` and `file` calls. A new
metadata cache in each interpreter accounts for exactly two additional
inspections, `image.exe` in `test_rebased_writable_alias` and `stack.exe` in
the managed method. The comparison removes only those two calls before
checking every original method. No translation, reference or observation
is reused across occurrences.

Dev and Sanitize configure 89 entries. Release smoke selects seven including
only the ordinary process entry with a 45 s target and 95 s timeout.
The wrapper checks the actual CTest commands, products, selectors, fixture,
lock, watchdogs and suite before running. Each group gets a fresh interpreter,
private mutable state and one execution slot per run. A common resource lock
serializes them on the existing three and two workers. The sum of the fixed
watchdogs bounds consumption without borrowing or retry. The reader also
checks positive finite individual durations, the sum, monotonic intervals
and shared run identity. Stage summaries separate summed CTest time, observed
owner span and gap, and fixture time. The gap includes interpreter turnover.
A failed CTest time can include forced cleanup.

The owner checks discovery against the partition. It emits a terminal digest
only after successful unittest cleanup, exact method and operation checks and
artifact publication. Admission requires both groups, no truncation on either
stream, matching preflight and JUnit inventories, and complete successful
results. Record and verification reopen the 36 ordered raw/traced retirement
records and the ten managed families in both modes with 31 independent
reference cases and five mutations. They bind the tested products, command
paths, producer, manifests and byte hashes. Neither group's variable output
enters the deterministic behavior comparison. Both coverage and managed
qualification retain Python admission, the 19 ordinary and five managed
selections, Windows and Wine requirements, 26 mandatory negatives and the
failure control. The matched-host comparison uses the same host reader.
Historical layouts retain their own emitter and scope checks. The Go tooling
and the frozen workload implementation were left untouched.

### Interruption and resource safety

An exclusive `guest-process.active` file precedes mutable owner work.
Unsettled calls stop subsequent launches. A hard stop leaves the build
quarantined even when CTest schedules the sibling. There is no PID-based
reclamation or inferred descendant exit. Normal assertion failures retain
independent sibling diagnostics. The tests exercise a one-second CTest
timeout under a real shared lock and POSIX cancellation with an independently
owned writer holding an open output file across owner termination. Subsequent
claims fail both while the writer is open and after its late write. Diagnostics
preserve actual available streams, identify a partial final line and never
complete a receipt. These controls establish isolation, without claiming
retirement of an arbitrary descendant.

The observer wraps synchronous calls only in the selected interpreter. It
restores the original callable and leaves launch, signaling, waits and reaping
with their prior owners. The production owner, one-second cleanup deadline,
10 and 30 s operation deadlines, Unicorn limits and workflow limits are
unchanged. No compiler, runtime, ABI, pointer lifetime or guest memory
semantics changed. [Recovery and diagnostic commands](../../../testing.md)
describe preserving a quarantined build. Detailed profiling remains opt-in.

## Local evidence and limits

This workspace was Linux x86-64 with Python 3.12.14, LLVM 23.1.5,
CMake 4.5.1, Ninja and Unicorn 2.1.4. Fresh Apple Silicon Dev, Sanitize and
Release were unavailable. The first two rows below are successful macOS ARM64
**prototype measurements from CI.6a**. The final two are supplemental Linux
runs that failed semantic comparisons. All times are seconds.

| Source | Fixture | Ordinary | Managed | Sum | Peak RSS |
| --- | ---: | ---: | ---: | ---: | --- |
| Archived Dev | 5.774 | 37.738 | 23.467 | 61.206 | 292.0 MiB |
| Archived Sanitize | 5.802 | 48.737 | 28.793 | 77.531 | 263.4 MiB |
| Linux Debug | 6.14 | 36.096 | 25.826 | 61.922 | 19.7 / 309.6 MiB |
| Linux ASan + UBSan | 5.59 | 52.315 | 38.303 | 90.617 | 20.5 / 308.7 MiB |

Archived RSS comes from each CTest wrapper's resource log. Linux pairs
are the individual Python owners' peak RSS, excluding children. The archived
totals differ by 16.325 s across configurations. One split sample per profile
cannot estimate within-profile variance, tail probabilities or hosted
reliability. The [original measurements](../ci6/README.md) retain the full
variation and censored hosted failures. The original eight-allocation history
reconstruction matched `ci6/history.json` byte for byte.

- Both archived partitions passed exact method, case and operation replay.
  A separate offline CTest control fed those events to the new unittest
  result owner and verified both terminal streams in each profile. This
  exercises controller logic without executing fresh macOS guests.
- Both supplemental builds exercised the original Python semantic methods
  with the existing research inspection probe, LLVM x86-64 Linux PIC override,
  and direct Clang link. Only the diagnostic projection maps those two tool
  names to their native roles. Both produced the complete ordered call,
  subtest and batch counts above, all 36 retirement records and all 36
  reference operations. **Both CTest entries failed in each build.** Four
  ordinary baseline comparisons across bounded table calls, repeated store
  after a void service and both zero-count directions returned `guard 3`.
  Four managed baseline REP comparisons failed in the two observed and two
  public controls. See the prior [Linux REP discrepancy](../../cpu3e-memory-events/README.md).
  No root cause is inferred for the other mismatches. No expected result was
  changed. These development runs used a dirty tree before the implementation
  commit and never issued qualifying receipts.
- Linux `runtime_contract` passed in both builds. `runtime_memory_qualification`
  passed Debug in 33.65 s and timed out at 120.11 s under sanitizers. That
  watchdog is independent of the process split. No sanitizer diagnostic
  appeared in the split logs. Sanitized memory validation remains incomplete.

### Diagnostics and serialization

Ten alternating enabled/disabled [trace replays](progress.json) per group
measured flushed progress to two temporary files with the same preloaded
events and summary checks. Median incremental costs were 9.43 / 4.65 ms
for Dev and 9.93 / 4.46 ms for Sanitize. These Linux measurements isolate
progress emission and exclude native scheduling, child execution and pipe
backpressure. The projected streams including the existing JUnit output and
4 KiB of framing peaked at 463,413 and 62,709 bytes. The live limits are
4,096 progress records and 384 KiB per group, with the existing 1 MiB CTest
limits on passed and failed output. The reader rejects either stream's
truncation marker. Progress plays no role in qualification.

The ten alternating final-document encoding controls reproduced the original
bytes and round-tripped compact JSON. Median encoding fell from 33.03 to
7.17 ms for Dev and 30.47 to 7.00 ms for Sanitize. The final documents are
larger than earlier checkpoints. This benchmark excludes I/O, replacement
and interruption. It does not establish full-run benefit or equivalence
through every failure boundary. A second encoding path was omitted. All
396 checkpoint opportunities, atomic replacement, format and artifact
validation remain as before.

### Regression results

- Twelve Python modules ran 535 tests with 14 failure reports and one
  case-insensitive-volume skip. The active bindings account for nine failure
  reports in 59 coverage tests, four in 66 qualification evidence tests and
  one in 16 dependency tests. One coverage method has two failing subtests.
  The three affected classes passed all 25 tests using isolated proposal
  fixtures. The default gate remains stale pending separate review.
- Passing modules covered process inventory (13), native qualification (6),
  managed admission (114), qualification (78), memory events (22), variants
  (9), execution observation (44) and fresh reference replay (35). The
  differential suite ran 73 with one skip. The first direct run failed both
  exit-status subcases of the descendant-writer test because container PID 1
  left orphan zombies. A disposable Linux subreaper outside the unmodified
  test process reaped those orphans. The one-second check then passed, as
  did the cancellation, single-reap and late-signal controls.
- Three build-wrapper checks and the three original trace controls passed.
  The fifth allocation replay validated 36 retirement rows per preset, both
  raw managed captures and Dev's historical producer. Sanitize remained
  ineligible. An offline projection of the old commands passed both 89-entry
  preflights. For a separate Dev cross-binding check the projection stripped
  the historical unittest `ok` suffix from one JSON line and used the pinned
  historical retirement reader. Changed product, run, manifest, capture,
  selector and record order all failed. No archive or live reader was relaxed.
- `make format-check` and `git diff --check` passed. Linux lint provisioning
  requires ARM64. `make lint` lacked that preset and the external Linux
  compile database was rejected for missing CLI and Apple harness units.
  No lint pass is claimed.

## Separate review and reproduction

The approved PR head was `835eae329f08230dd4b0be84eddd1c801a6db610`.
Current main was `9c55afbbfa141a3baaf2ffefcc9307586b54c081` including TOOL.2c.
The common ancestor was `451cb43ea53a6bb6622287350cacacec411176dc`.
Git's merge-tree check produced integration tree
`2158c0606ad23efdb8a11e5c68695857422cc4bb` without a merge commit.
All 134 proposed bound files have identical bytes there and at the
implementation commit.

[The proposal](proposal.json) retains the prior 96-path union, records ten
changed prior hashes and adds 38 paths. The shared scope covers admission,
the reopened raw owners, fixture inputs and regression dependencies.
All predecessor-specific dependencies remain. Each proposed `.ci6.v1`
object changes only the ID, source map and, for managed objects, the
recorder manifest hash. Definitions, inputs, comparison rules, observations,
references, scope and limitations are preserved. The file includes the full
29 objects, per-form association replacements, and 29 observation and 29
form digest transitions from each base. Seven forms depend on multiple
contracts. Three of 32 forms are unaffected. Both default and isolated
proposal structural and historical checks passed against both bases.
The proposal's SHA-256 is
`923a2ff850bc795b2eb12217287f26eb51e1cc272fc3f9c5eed3e7272557370f`.

Run from the repository root with the implementation checkout, full Git
history and pinned Python dependencies. The checker uses disposable JSON
inputs and synthetic test fixtures. It never installs the candidate.

```sh
d=docs/research/compilation-validation/ci6b
python3 -B "$d/propose.py" | cmp - "$d/proposal.json"
FORGE_STYLE_BASE=9c55afbbfa141a3baaf2ffefcc9307586b54c081 python3 -B "$d/check_proposal.py"
t=$(mktemp -d)
unzip -q "$d/../ci6/local-validation.zip" -d "$t"
(cd "$t" && sha256sum -c files.sha256)
python3 -B "$d/replay.py" "$t"
```

[Local validation bundle](validation.zip) contains the supplemental controller
and build scripts, both Linux JUnit files, progress and capture documents,
retirement manifests, test and failure logs, encoding results and checksums.
It excludes binaries and artifact trees and cannot serve as a native producer.
The one-off scripts retain their original temporary paths. The bundle SHA-256
is `74e00b9944728986ccb4cc0b426b37d114356f7d6679b07e2cd375c0b4506adb`.
Separate maintainer review is required before any contract activation.
