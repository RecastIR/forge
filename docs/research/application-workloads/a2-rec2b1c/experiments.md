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
