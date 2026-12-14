# Scheduling fresh publications without hiding queue time

[Overview](README.md) · [Capacity arithmetic](budgets.md) · [Launch experiments](launch-latency.md)

## Fixed baseline

The [#132 diagnostic](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/attribution.md)
selected the fixture and three one-slot Dev tests. All three started before
the first timeout. All three exhausted 180 s despite no concurrent heavy
build being required to reproduce failure. The 25 visible console successes
took 96.085 s and 236 native calls in the earlier isolated profile. Their
completion time in the stopped cohort is unknown. Sampled CPU idle of
83.51–90.50% neither establishes spare launch capacity nor attributes a
host-service delay. There is no treatment observation.

Retain [CTest](../../../../tests/CMakeLists.txt) as the sole test scheduler.
The host grant admits a job. A permit below admits a particular operation
within a job. Neither selects tests or gives CTest a second run queue.

| Pressure | Constraints in the comparison | What to measure |
| --- | --- | --- |
| Preparation and build | Three build workers. No independent heavy job. Dev fixtures take two slots with cost 8, build_config two with cost 350. Preserve the fixture edge, one-slot provisioning/style, serial summary and serial nested CTest. | Provision, cold and incremental build, regenerated PE hashes, fixture end, build_config start and overlap with driver links. COST is a scheduling hint. |
| Dev | Three CTest workers. Console, stack and image can overlap. Include executable, jump and process neighbors in full-job review. | Original queue and actual starts, simultaneous link/publication/first-use intervals, progress and worst companion finish. |
| Sanitize | Two CTest workers. Image already reserves both because of prior overlap. Executable can overlap console. | Keep instrumentation and symbolizers. Include 300 s console and both process deadlines. Avoid inferring Dev behavior from Sanitize. |
| Release and differential | One worker for the seven selected Release entries, separate Xcode checks. Preserve four hosted differential workers and their partitioning. | Serial admission overhead, configuration reuse, synchronous command and negative costs, later references, collection and total job time. |

Use explicit effective worker counts in evidence. Local defaults and hosted
overrides in the [testing guide](../../../testing.md) do not establish what
a particular run used.

## Alternatives and first treatment to cost

1. **Existing CTest reservations.** A larger PROCESSORS request or a
   common test lock can move waiting before test start. It is the lowest
   complexity comparison if overlap is the only issue. It serializes
   unrelated work inside long suites, can starve a two-slot test and
   changes the configured graph. It cannot by itself recover the isolated
   target gaps. Model queue displacement before proposing any such edit.
2. **Coordinate only the identified launch pressure.** First model a
   single FIFO permit shared by the admitted launch-heavy drivers for a
   fresh publication through completion of its first required invocation.
   Compare with unrestricted scheduling at identical worker counts.
   Only test a narrower window or a wider limit in a separately frozen
   follow-up if the bottleneck is identified. The feasibility calculation below
   rules out recommending this policy for activation on present evidence.
3. **Separate build pressure.** Preserve the existing build/test phases.
   Measure nested build overlap explicitly. Where identical evidence could
   be preserved, model deferring a conflicting publication until a build
   burst finishes. Charge the wait. Avoid a new global build lock or an
   extra hosted allocation. No evidence shows this alone would fix #132.
4. **Decompose externally only after internal grouping proves inadequate.**
   A split changes fixture expansion, setup, CTest identities and evidence
   consumers. It buys neither extra watchdog allowances nor fewer launches.

### Internal permit semantics

Use reviewed publication-to-use edges, never an elapsed-time classifier.
Request before the earliest controllable publishing command, which can be
a whole synchronous lift or link. Keep deployment, required inspection,
first invocation, stream collection and settlement in the same permit.
Release on a verified terminal path. A rejected publication with no launch
still needs its expected failure and cleanup. Later required calls retain
their original position, input and environment. No warmup or result reuse.

The operation owner from [settlement](settlement.md) holds the queue.
Allow at most one pending request per participating driver, with stable
arrival sequence and planned occurrence as tie-breaker. No bypass,
speculative publication, nested permit or independent worker pool.
Dependencies within an admitted sequence borrow its permit. Reject cycles
or a plan that holds a permit while waiting for another queued driver.
No wait under a transition lock. Recheck remaining budget at entry and
grant. If a mandatory next sequence cannot fit, close new admission and
report capacity failure. Never skip to easier work.

Cancel queued entries immediately on the shared stop. Keep active
obligations through settlement. On disconnect, unresolved work blocks
further dispatch even when CTest releases a slot. Never return a permit
on a guessed timeout. Refuse unsupported implicit publication edges until
they have an explicit owner. Bind each request, grant, refusal, close,
queue duration and overlap to [independent receipts](evidence.md).

### Feasibility before any comparison

For a simultaneous cohort with one permit, the sum of protected service
times due by any common deadline cannot exceed available permit time.
Include already running work and all required publication predecessors.
Check the same constraint on later release windows, then replay original
dependencies, per-driver serial order, CTest slots and deadlines. Passing
this necessary condition does not establish feasibility.

As an optimistic sensitivity check, suppose only the Dev console first-use
proxy occupied the permit and its 123.961 s stayed unchanged. That leaves
**56.039 s** of a common 180 s window for both companions' protected work
and all protected publication costs. At 144 s the residual is **20.039 s**
for work due by then. The 144 s target applies to console alone here.

A tighter [offline reconstruction](integration.md#offline-replay) starts
each modeled interval with the last successful lift, contract or xcrun
before a first-use proxy within that method. It counts the commands
between those endpoints once. Later uses without a new producer stay
outside the interval.

| Profile | Windows | Producer s | Intervening commands s | First use s | Protected command sum s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev console | 305 | 47.694 | 0.005 | 123.961 | 171.660 |
| Sanitize executable | 234 | 39.592 | 0.223 | 106.066 | 145.881 |

In that model Dev leaves just **8.340 s** for the combined protected work
of stack and image by the common watchdog, even if every other console
cost can overlap them. A hypothetical 5 s per companion already demands
181.660 s. Sanitize has a different companion deadline. Do not apply
the Dev overlap assumption there. Both protected sums alone exceed 144 s.
These intervals omit gaps, use command order as a proxy for product
identity and assume unchanged service times. The stopped records lack
complete companion demand. The calculation tests sensitivity. Actual lock
duration and feasibility remain unknown.

On current evidence, withhold a full publication-through-execution lock.
First isolate the delay under [L1](launch-latency.md). If evidence locates
a shorter contention window, price that window and compare its queue cost
to a CTest reservation before proposing any treatment.

Before requesting a treatment, replay measured or conservatively bounded
windows with and without coordination. Record unknown ranges as unresolved.
Require a credible reduction in interference **and** a separately costed
way to close each [isolated gap](budgets.md). Reject a treatment that only
moves time into fixtures, a delayed companion, cleanup or the enclosing
job. Measure the full critical path, queue distribution, maximum wait,
peak demand, each suite, every budget and total allocation. Preserve slow
samples, first failure and partial evidence.

## Semantic grouping

Label methods inside the current drivers without reordering or changing
setup, cleanup or workspaces. Preserve [#129's 101-method partition](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/inventory.md).
Console groups have 20 control, 16 CRT and 17 I/O methods. Executable
has 7 publication, 18 execution, 19 lifecycle, one saved-dispatch and
three EntryLifecycle methods. Interleaved labels remain interleaved.
Keep all 16 stack and 31 image plus two scaling methods. A historical
profile label cannot replace discovery on a new tree.

If a future split is essential for isolating failure, demonstrate a
disjoint, exhaustive ordered union, identical fixture and process
freshness, a single inherited deadline and bounded extra setup. Review
Release selection, process command anchors, JUnit, producer archives,
reference consumers and observer identities together. Retain predecessor
requirements until an approved transition. Never award both sets credit.
