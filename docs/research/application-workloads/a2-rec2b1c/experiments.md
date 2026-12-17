# Bounded diagnostic campaign

## Frozen design

Only after a clean source check and exclusive resource clearance, use the
[allocation manifest](plan.json). Recheck the two-task limit, Q2 status
and owner reservations before every block. An idle thread alone is
insufficient. Require evidence of Q2 completion or release, no conflicting
reservation and a private root. Do not query unrelated processes. Take
aggregate CPU, load and VM pressure samples. Preserve the older interrupted
Dev, Sanitize and differential roots. No root reclamation.

Use the canonical Homebrew opt Python 3.12.16 with the pinned venv packages
via PYTHONPATH. Verify the executable, base and launched interpreter, both
CMake cache variables, registered commands, source, fixtures and product
hashes. Existing verified products are read-only diagnostic inputs.
All new programs must be freshly published under test-owned directories.

* **Dev PR #129.** Run Console.test_hello twice, minimal and detailed
  observation, two launches each. Use the normal greeting and altered bytes.
* **Sanitize PR #129.** Run Native.test_compiled_programs twice. Its five
  images × two variants × two required launches yield twenty per pass.
  Alternate detailed observation by publication, reverse in pass two.
  Assess first and second calls separately. No additional warmup.
* **Main Dev.** Secondary control with the same hello test and reversed
  observer order, four launches only if available without displacing pairs.

Measure launch request, first available identity, launch handoff, first
observed stream data and EOF, direct terminal observation, collection,
cleanup and CPU via a scoped CPython monitoring hook. Control arms retain
the same ordinary commands with outer timing only. Compare like ordinals.
Never poll, wait, signal, read a pipe or change deadlines from the observer.
First output and wait return give parent landmarks. Leave kernel exit,
guest entry and unobserved activity unknown.

## Decision and ordering before any suite

Test a candidate only after establishing a permitted mechanism and a frozen
candidate commit. Require exact PR #129 versus a separately recorded
integration with that infrastructure commit. The latter must preserve both
parents. Main is never an application arm. Use pristine per-arm fixtures,
equivalent commands, environments, tools, observed products, method order,
original test assertions and complete streams. Check the original 64 saved
rows on each Sanitize executable invocation.

| Pair slot | Preset and target | Order |
|---|---|---|
| 1 | Dev console | baseline then candidate |
| 2 | Sanitize executable | baseline then candidate |
| 3 | Dev console | candidate then baseline |
| 4 | Sanitize executable | candidate then baseline |
| 5 | Dev console | baseline then candidate |
| 6 | Sanitize executable | baseline then candidate |

Reverse slots 5 and 6 only after documenting a measured reason. Three
workers on Dev with guest_image and guest_stack exercise launch and
compilation pressure without taking on another retirement owner.
This approximates the historical guest_image/process overlap. Two on
Sanitize with native_console reproduce the observed suite overlap.
Measure actual overlap. Each cohort includes the normal PE fixture and
uses existing CTest scheduling, deadlines, stop-on-failure and 1 MiB
per-stream limits. No simultaneous presets. These are selected cohorts.

Without a defensible candidate, do not run paired comparisons. Allow at
most one unpaired baseline per target in the same order if it resolves
a remaining scheduling or scale question. Count each against the ceiling.
A single pair or missing repeatability at allocation exhaustion yields
insufficient evidence for readiness.

## Limits

Charge all exclusive preparation, builds, controls, diagnostics, collection
and settlement to one monotonic 3,600 s ledger. Maximum 48 focused launches
and 12 threatened-suite invocations across six pairs. Before admitting a
pair reserve both arms at the larger co-scheduled watchdog (180 or 300 s
per arm), plus fixture, preparation, evidence and cleanup time. Reserve
at least 120 s beyond those two suite windows, more if setup or observed
pressure warrants it. Never shorten a production command for the budget.

Stop at the first new watchdog, uncertain settlement, identity or semantics
mismatch, loss of required evidence, uncontrolled heavy overlap or spent
allocation. Keep partial output and reservations. No retry, replacement,
relabeling, automatic extension or reuse of results. An incomplete stopped
run remains incomplete. No four-worker differential rerun, hosted run,
aggregate qualification or application execution.

## Preflight correction within the original allocation

The first Dev minimal-observation method passed both launches. The adapter
then compared the literal filename `trace.jsonl` to the preceding slot
name. It refused to schedule Dev detailed observation before creating that
directory, entering unittest or launching any test command. The first
trace, ten stream files and successful completion were checked. No
watchdog, incorrect result, owner failure or producer drift occurred.

Keep the original stop marker, sample, traceback and allocation clock.
The corrected prefix check pins their original evidence and allows only
the five untouched slots in order. It checks all attempt directories,
including any without a terminal trace. An already observed slot or a
skipped one is refused. New logs have distinct names. No observations
are retried. All time spent reconciling this preflight is charged.

## Execution record · December 13, 2026

The experiment stopped at the first timed-out cohort. All six focused
methods ran once. Counts include both minimal and detailed observation.

| Order | Subject | Method | Launches | Full method s | Outcome |
|---|---|---|---:|---:|---|
| 1 | #129 Dev | hello minimal | 2 | 1.407 | passed |
| 2 | #129 Dev | hello detailed | 2 | 1.195 | passed after the documented preflight refusal |
| 3 | #129 Sanitize | compiled programs, detailed on zero-based even deployments | 20 | 6.558 | passed |
| 4 | #129 Sanitize | compiled programs, detailed on odd deployments | 20 | 6.434 | passed |
| 5 | Main Dev | hello detailed | 2 | 1.076 | passed |
| 6 | Main Dev | hello minimal | 2 | 1.054 | passed |
| 7 | #129 Dev | uninstrumented console plus stack and image | 1 suite attempt | 180.104 | three concurrent timeouts |

The six methods issued 120 commands total. The 48 native results include
eight exact original or changed greetings, 32 exits of 42 and eight expected
125 memory faults with exact diagnostic bytes. The new faults are from
`test_compiled_programs`. They do not measure saved-import mutations.
The `subtest` field is the expected historical command label by ordinal.
It was not independently sampled live. The actual tests made their normal
assertions. The adapter checked command basename, PE where present, deadline,
launch count, return status and file continuity. It did not capture a full
environment snapshot or every dynamic argv. See [attribution](attribution.md).

**No treatment was identified.** The focused delay persisted outside
observer setup and pipe cleanup. Removing required fresh publications or
reusing the second outcome would change the experiment. No permitted small
change had a credible path to the required margins. Main used its separate
verified producer and copied identical hello input as a secondary observer
control. It displaced no matched block. The one unpaired Dev baseline
addressed the remaining question about simultaneous consumers on a cleared
host. No pair was started, no candidate ran and no Sanitize suite followed.
There are zero complete threatened-suite results, one attempt charged to
the ceiling of 12, zero of six pairs and 48 of 48 focused observations.

### Allocation and clearance

The [start](evidence/start.json) and [stop](evidence/end.json) bound
**540.422 of 3,600 seconds** through initial failure collection and stop
confirmation. CTest returned 8 at +434.955 s. No extension or use of the
remaining allowance. Offline redaction, replay and writing were separate.
The private reservation remains quarantined beyond the experiment. This
duration is not an assertion that all descendants settled within that time.

Only this Forge task was active in the inspected task list. Before blocks
the operator checked the approved task limit, Q2 revision and both retired
records, no conflicting active, reservation or unsettled marker at those
roots and the retained focused roots, clean source identities and a private
allocation. The checks cover cooperating owners. They cannot exclude
unregistered work. Historical interrupted roots were excluded from reuse.
Pre/post samples and [four in-run samples](evidence/dev.samples) use
monotonic ns, UTC ns, load averages, Darwin memory pressure level and
aggregate `top -l 2 -s 1 -n 0 -F` figures. During CTest sampled idle was
83.51–90.50%, one-minute load 1.32–2.17 and pressure level 1. These samples
cannot establish per-child scheduling delay or exclude transient pressure.
No unrelated process identities were inspected.

### Materialization and interruption

[Context](context.json) records the exact normalized CTest argv, launcher
environment subset, source and run ID. The operator ran cache-only
`make provision PRESET=dev CACHE_ONLY=1` and `make configure PRESET=dev`
on #129 with a fresh build directory. No heavy rebuild. Public and internal
Python entries, build type, preset, sanitizer switch, source, C++ compiler,
LLVM and generator cache entries agreed with the original focused build.
Six historical product hashes matched. Five additional dependencies were
hashed at source and after copying from that same build. These five have
local provenance only. The [11 products](evidence/dev.products.json)
were rehashed after failure. The [89 configured entries](evidence/dev.inventory.json.gz)
passed the existing reader. The four selected commands matched the old
registrations after changing the build root. CTest generated [298 fresh
PEs](evidence/dev.fixtures.json) matching the retained set by name and
digest. Fixture output retains both lld-link warnings.

The scheduler ran three single-slot tests under the normal Dev limit.
`--stop-on-failure` stopped new dispatch. All three were already running.
The [JUnit](evidence/dev.xml.gz), [LastTest log](evidence/dev.LastTest.log.gz),
[outer times](evidence/dev.ctest.time), [stop](evidence/halted) and
[watchdog](evidence/watchdog) record the interruption. CTest returned
and reported the direct test results. There is no independent proof of
descendant retirement. The campaign's `active` marker still contains the
start record. Preserve `build/tmp/rec2b1c` in this research worktree,
including `cohorts/dev`. Do not clear, reuse or restart it. No attempt was
made to infer ownership from a PID, signal a process or reclaim a root.
