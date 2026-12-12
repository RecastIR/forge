# CI.6a — Bounding guest process qualification

**Proposal for review. EXEC remains frozen.** Split the existing process suite
at its managed-memory capture boundary. Keep 27 methods together and give
the one method that owns the managed matrix its own mandatory native entry.
Run them under one lock. Request **95 s + 65 s = 160 s per native preset**
with engineering targets of 75 s and 50 s. The active single 120 s watchdog,
scheduling, receipts and all qualification selections are unchanged.
See the [alternatives, budget and implementation proposal](architecture.md).

## What failed

The suite grew inside a method. CPU2 added 15 managed preparation groups and
130 baseline/O2 guest observations. It also expanded the independent reference.
EXEC added two CTests outside this suite. The 28 process methods did not change
across the inspected revisions. A high count of small, synchronous native
operations combined with large variation in their cost leaves insufficient
headroom. **High confidence** in the workload increase and unreliable budget,
**moderate confidence** that accumulated work explains the observed deadline
crossings. The records do not isolate a single stall, establish a common
machine-level cause, or identify an incorrect guest result.

The [historical extraction](history.json) records original producer IDs, JUnit
hashes, method order and per-family command costs. The [job timeline](overlap.json)
contains selected original log lines, job IDs and observed worker counts.
Seconds below are JUnit durations. A timeout is a censored observation.

| Ordinary run | Dev | Sanitize | Release smoke | Sanitize recorder | Disposition |
| --- | ---: | ---: | ---: | ---: | --- |
| [CPU2 first](../../application-workloads/a1-cpu2/hosted-qualification.md) 48811927002 | 56.95 | unavailable | 36.13 | — | Other gates failed |
| [CPU2 second](../../application-workloads/a1-cpu2/second-qualification.md) 48836006383 | 71.73 | timeout 120.020 | 22.43 | 46.79 | No Sanitize producer |
| [CPU2 third](../../application-workloads/a1-cpu2/qualification.md) 48860423553 | 60.14 | 103.375 | 20.14 | 44.06 | CPU2 qualified, 16.625 s margin |
| [EXEC first](../../application-workloads/a1-exec1/hosted-qualification.md) 48769735687 | 49.38 | 76.103 | 25.01 | 14.07 | Analysis ownership missing |
| [EXEC second](../../application-workloads/a1-exec1/hosted-qualification-second.md) 48811671507 | 41.94 | 90.507 | 24.50 | 18.17 | Separate synthetic evidence failure |
| [EXEC third](../../application-workloads/a1-exec1/hosted-qualification-third.md) 48826002312 | — | — | 22.29 | — | No Dev or Sanitize runner |
| [EXEC fourth](../../application-workloads/a1-exec1/hosted-qualification-fourth.md) 48877853344 | 38.25 | 76.405 | 32.51 | 26.45 | Debug O2 SBB retirement unconfirmed |
| [EXEC fifth](../../application-workloads/a1-exec1/hosted-qualification-fifth.md) 48892092174 | 72.30 | timeout 120.035 | 21.27 | 49.08 | No Sanitize producer |

[Main 48888783425](https://github.com/RecastIR/forge/actions/runs/48888783425/job/150352026507)
at `dfe64c0` also timed out at 120.48 s, with 25 visible method names.
[TOOL.2b 48888830805](https://github.com/RecastIR/forge/actions/runs/48888830805/job/150351576822)
completed in 68.10 s. These are contextual log observations only.
The [separate diagnostic 48893306283](../../application-workloads/a1-exec1/retirement-diagnostic.md)
remains closed under Disposition D. No prior success repairs a failed producer.

### Attribution and competing explanations

The four principal Sanitize jobs used two workers. For CPU2 second, the only
overlap was the last 0.50 s of `guest_service_abi`. CPU2 third and EXEC fourth
and fifth overlapped `guest_lstrlen` for 1.54, 1.19 and 3.62 s respectively.
No new CTest started until the process entry ended. Dev overlapped
`native_console` and `guest_image` or `guest_service_abi` for much longer.
The EXEC fifth Dev overlap lasted about 52 s. Simultaneous CTest occupancy
alone is a weak explanation for sustained Sanitize delay. Other machine load,
scheduling, I/O and thermal conditions were not sampled by these jobs.

The two EXEC tested merges share the same test tree, compiler, runtime and
native action. Sanitize used the same image 20261207.0551.1, macOS 26.7.3,
3 CPUs, 7 GiB and Xcode 26.6. A change in suite content cannot explain the
difference between these two samples. CPU2 second used a different image.
Neither CPU2 failure nor EXEC failure identifies a sanitizer defect.

| Sanitize managed interval in seconds | EXEC fourth | EXEC fifth |
| --- | ---: | ---: |
| 29 translations | 3.535 | 5.955 |
| 29 baseline verifications and 29 optimizations | 0.996 | 2.011 |
| 58 objects | 1.195 | 2.226 |
| 58 links | 5.939 | 11.954 |
| 58 guest processes | 5.848 | 11.035 |
| Group command subtotal | 17.512 | 33.181 |
| Other recorder work | 8.940 | 15.902 |
| Recorder total | 26.453 | 49.083 |
| CTest time outside recorder | 49.952 | ≥ 70.952 |

Command rows include the recorder's before/after file identity work. They
exclude the following atomic checkpoint. Other recorder work includes setup,
reference operations, artifact copies, validation and serialization. Avoid
adding nested timers. The slowest recorded fifth managed group command was
a 0.522 s link. The new CPU2 families alone used 18.84, 13.00, 9.00 and
16.04 s of group commands across the four Sanitize runs. Complete raw captures
and 36-record manifests survived both timeouts. Most of the excess cannot
be attributed to one guest process or a missing reference. Earlier runs
without CPU2 had smaller capture totals, but different hosts and revisions
preclude an exact causal subtraction.

### Why timeout output ends early

Both principal failures show 27 method names, through `test_virtual_protect`
with `ok`. Alphabetical discovery leaves `test_writable_code_is_not_emitted`,
which checks three original/mutated root pairs. It took 0.15–0.26 s locally.
The absence of its name cannot establish whether it started, which call was
active or whether cleanup was pending.

[CTest 4.5.1 buffers whole lines](https://github.com/Kitware/CMake/blob/v4.5.1/Source/CTest/cmProcess.cxx#L170-L253)
and [drops the read handle on forced timeout before killing the process](https://github.com/Kitware/CMake/blob/v4.5.1/Source/CTest/cmProcess.cxx#L278-L315).
Verbose unittest can flush a partial line without a newline. A disposable
one-second CTest with a single sleeping interpreter reproduced this loss.
All three newline-terminated progress records survived, the flushed unfinished
line disappeared from JUnit, and a partial file tail remained visibly incomplete.
The expected timeout returned CTest status 8. This was a reporting control,
with no guest, SBB replay or change to any registered test.

At approximately +120 s in each failure, the shell reported denied `/bin/ps`.
[The Darwin KWSys kill path](https://github.com/Kitware/CMake/blob/v4.5.1/Source/kwsys/ProcessUNIX.c#L2354-L2467)
uses `ps axo pid,ppid` through a shell to find descendants. The same string
is present in local CTest 4.5.1. This timing and call path strongly support
a timeout-cleanup caller. There is no retained parent PID trace. Denied
enumeration can leave descendant settlement unknown. It cannot establish
that a child survived, that enumeration caused the elapsed time or that the
earlier differential `killpg(..., 0)` denial recurred.

## What grew

[Source identities](bindings.json) cover pre-CPU2 `699f6fa`, the two CPU2
producers `1c52b9c` and `2904276`, integrated CPU2 `4f6690d`, the EXEC
implementation `978695b`, fourth EXEC `28aba55`, main `451cb43`, fifth
EXEC `a66d5a4` and PR baseline `0caf52fc65e2f6529742cf5d445767f8248ce068`.
The file lists the complete revisions, trees and object IDs. The implementation
revision merges CPU2 into the workspace branch. The Python process test has identical
bytes across these snapshots. The integration tree remains
`f48953de1fc0cccccbb6f9b70d54888fdd87307c` from qualified CPU2 through
integrated EXEC. The managed catalogue and independent reference changed
between pre-CPU2 and CPU2.

| Per full capture | Pre-CPU2 | Qualified CPU2 | Integrated EXEC and CI.6a |
| --- | ---: | ---: | ---: |
| Methods / nested subtest entries | 28 / 205 | 28 / 250 | 28 / 250 |
| Managed families / groups | 5 / 14 | 10 / 29 | 10 / 29 |
| Managed inputs / baseline plus O2 occurrences | 38 / 76 | 103 / 206 | 103 / 206 |
| Independent Unicorn cases | 17 | 31 | 31 |
| All batches / linked products | 78 / 174 | 93 / 204 | 93 / 204 |
| All guest occurrences / direct child launches | 500 / 764 | 630 / 904 | 630 / 904 |

Earlier whole-suite counts are reconstructions under the observed local
host-query pattern. Only CI.6a measured all launches. The earlier captures
directly establish the managed matrices. The first five families cover scalar
faults, exact width, prior stores, REP progress and crossing rejection. Each of
`and32mi`, `cmp32mr`, `cmp32mi`, `cmp64mi32` and `or32rm` adds ten observed
cases, two public controls and one transformed crossing. Each runs twice.
That adds 15 translations, 15 baseline checks, 15 optimizations, 30 objects,
30 links, 30 guest launches and five metadata inspections of transformed
images. The 140 extra calls explain the projected delta. The managed reference
producer executes 14 more independent cases in-process.

The [CTest registration](../../../../tests/CMakeLists.txt#L741-L745) runs
[the existing unittest owner](../../../../tests/integration/test_process.py)
with `pe_images`, skip code 77 and a 120 s timeout. The prerequisite
`fixtures` is separate. In each second profiled trial it launched 392
`llvm-mc`, 311 `lld-link`, 32 `clang`, 23 `llvm-dlltool` and eight
`llvm-readobj` commands for the full fixture set. CPU2 added
`memory-operands.exe` to generation. Managed cases use roots in the existing
image fixture, including transformed adjacent sections. EXEC added
`workspace_observations` and `workspace_reference` outside this test,
plus the differential workspace harness. It added no process batches.

### Coverage comparison

[Inventory](inventory.json) preserves method order, nested subtest arguments,
ordered batches, fixture and entry, options, named case IDs or zero-based
positions, a digest of the complete input/expectation vectors, and the
ordered command sequence including deadlines, status and occurrence counts.
Use the method, batch index, case and variant together, retaining trace mode
and order for retirement. Repeated values remain independent occurrences.
The [local evidence](local-validation.zip) includes the raw events, including
all nested enter/leave pairs. The snapshots support comparison only. The
test owner and its existing reference and evidence readers govern acceptance.

| Original measured inventory | Methods | Subtests | Batches | Direct launches | Guest launches | Guest occurrences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordinary including retirement | 27 | 162 | 64 | 622 | 146 | 424 |
| Of which retirement alone | 1 | 45 | 9 | 148 | 36 | 196 |
| Managed plus reference | 1 | 88 | 29 | 282 | 58 | 206 |
| Total | 28 | 250 | 93 | 904 | 204 | 630 |

- The 904 comprise 38 metadata inspections, 100 lift calls, 47 standalone
  verifications, 93 optimizations, 204 object generations, 204 host links,
  204 guest launches, six Git queries, four version calls, two reference
  `llvm-readobj` calls and two incidental platform queries. The trace reader
  explicitly classifies `uname` and `file` as host calls. This count stops at
  direct subprocesses and excludes children of tools such as the linker driver.
- Seven lift calls outside the 93 batches exercise guest stack overlap and
  three original/mutated writable-code pairs. Preserve status 1, empty output
  and the precise diagnostics for all four rejected inputs. Keep service,
  callback, import, stack, atomicity, occurrence, fault and continuation
  assertions in the existing methods. Preserve entry, import, stderr and
  ordered result comparisons for both native variants.
- Nine retirement roots cover direct, before-call, indirect, runtime,
  runtime-then-fault, callback, repeat in each direction and exit. Each has
  raw and traced products for baseline and O2. Preserve pre-registration,
  unique tokens, ordered events, effects, last error, stack windows, pending
  progress and raw/traced agreement. Require all 36 validated records, their
  files and the complete v3 manifest bound to the producer and JUnit digest.
- The managed method records an independent original-fixture reference
  before target inspection. Keep all five mutation controls, reference
  formulas, P0 public parity, P1 failure-edge and P2 retained observations
  where specified. Keep every artifact, tool and source check in
  [the recorder](../../../../tests/integration/memory_events.py) and
  [the reader](../../../../tests/differential/qualification_evidence.py).
  An interrupted capture or skipped method cannot establish a required run.
- Both full native presets use Debug builds. Release smoke currently
  discovers 28 methods and skips the managed capture by design when its
  destination is absent. Retain the actual 27-method smoke scope. The
  Release and Debug differential stages are separate consumers.

## Measured efficiency opportunities

Two sets of artifact hashes in `checks/products.out` show 21 distinct
unobserved translations for 29 managed groups. The eight duplicates pair
observed and public controls. In each preset **all 29 baseline IR files,
29 optimized files, 58 objects and 58 executables are distinct within
their respective sets**. Each group currently owes a real translation
receipt. Sharing its input bytes would save at most eight translations
under a different evidence contract. Do not reuse those results. Harness
objects, runtime archives and fixture preparation are already shared.
The interpreter cache already handles repeated immutable fixture metadata.
A wider cache would have to bind exact PE and transformation, root/base,
observer, compiler, flags, variant, target, SDK, instrumentation, runtime,
support objects and all dependencies. Defer any such design.

There is a smaller opportunity in checkpoint formatting. The recorder
atomically replaces its growing document 396 times. Two final-document
encoding controls alternated pretty and compact sorted JSON ten times
each. Median encoding fell from 24.73 to 6.24 ms for Dev and 24.60 to
6.25 ms for Sanitize, with about 27% fewer bytes. The existing encoder
reproduced original bytes. Both encodings round-tripped all fields.
This isolates redundant whitespace only. Earlier snapshots are smaller,
and the benchmark excludes I/O and replacement. The entire observed save
interval of about six seconds bounds the local opportunity.

If approved, test compact intermediate writes in the existing recorder,
keeping the final format, every checkpoint, atomic replacement, original
evidence and hash validation. Check success, assertion failure, interruption
before and after replacement, malformed tails, changed inputs, byte digests
and both generations of reader. Compare fresh full runs before adoption.
Keep before/after identity reads and independent initialization. They detect
changes across operations. No excessive polling was demonstrated.
The two incidental host queries together took under 8 ms locally. No helper
or cleanup optimization is justified.

## Decision and scope

Review the [measurement protocol, costs and limitations](validation.md)
and [implementation proposal](architecture.md). Decide on the two-entry
partition, mutual exclusion, 95/65 s limits, explicit aggregate 160 s,
completion and admission rules, and whether to include the compact-write
trial. Review the proposed contract transitions separately against actual
implementation bytes. CI.6a activates none of these changes.

This work occupies the frozen EXEC slot on [draft PR #106](https://github.com/RecastIR/forge/pull/106).
The parallel tooling branch [#110](https://github.com/RecastIR/forge/pull/110)
advanced from `f2557a9f8df0a95bfc80c18c3d748aebd843b8aa` to
`2694d417cb802bbc5b3743f0b85f101742cb9d68` during the investigation.
It remains separate. Main `451cb43ea53a6bb6622287350cacacec411176dc`
was already an ancestor of the PR baseline. At publication preflight both
PRs were drafts and no recent allocation was active.
CI.6a preserves CPU forms, checked memory, execution retirement, separate
workspace initialization/invocation/readback, 11,184-byte observations and
independent return and store results. Both frozen zlib PEs, corpus, A1V1
serialization and Windows reference remain untouched. No A1.2 execution.

CI.6b requires explicit authorization, implementation review and local
validation. No separate hosted experiment is requested. CI.6c would require
new authorization for one complete ordinary qualification of the reviewed,
integrated candidate. Only that candidate's current producers can meet its
obligations. Neither historical nor local results grant qualification.
