# CPU.3f qualification accounting scalability

## Baseline, environment and comparability

The implementation baseline is merged CPU.3e.1 / PR #91 at
`7fce6b2d246a72bc553bd00d5039f58a62e62135`. It contains accepted EXEC.2b.2,
HOST.1 and PATCH.1 integration. The authoritative inventory is 26 claims, 139
semantic obligations, 138 retained observation contracts and 18 active contracts.
All 18 named hosted requirements remain separate from these measurements.

Measurements use the same Linux x86-64 container, CPython 3.12.16 and Git
configuration. Exact platform, Git version, source SHA-256 identities, worktree
status, input counts, script identity, durations, maximum RSS, Python file-open
counts and child-process counts are retained in
[`performance/summary.json`](performance/summary.json) and the individual samples.
The original unmodified suite was measured before source edits. Later source
and contract changes are recorded as dirty worktree identities, not attributed
to the unchanged baseline commit. The source hashes were checked before and
after each detailed sample.

A resource description read afterward in the same container reports Intel Xeon
Platinum 8573C and nine logical CPUs in the process affinity mask; see
[`performance/host-resources.json`](performance/host-resources.json). Cgroup CPU
and memory limit files were not exposed, so no dedicated-CPU or unlimited-memory
assumption is made from that description.

The three earlier CPU.3c/3d/3e.1 timings motivated this investigation. They are
not used as a controlled regression comparison. The before/after workloads here
retain the same 76 accounting assertions, case owners, 26 claims, 139
obligations, 18 active observation scopes and configuration matrix. The after
inventory additionally validates five retained managed predecessors introduced
by the explicit v4→v5 transitions. This is a slightly larger immutable-history
workload, not a reduction in checks or historical coverage.

An independently started process measures cold Python imports plus the complete
workload. It does **not** imply a flushed OS page cache. A four-invocation process
separately measures the first invocation and three subsequent validations;
there is no cross-invocation result cache. cProfile/audit samples remain separate
from unprofiled durations because instrumentation adds substantial overhead.
RSS is Linux process-lifetime high water in KiB. Child RSS is the largest reaped
child value exposed by `getrusage`, not the sum of a live process tree. Python
open events are not kernel disk reads or I/O performed inside Git.
The initial untraced probe's zero instrumentation counters mean those counters
were not collected; the separately instrumented samples establish actual file
and subprocess counts.

## Measured cost drivers

The initial representative observation-contract test spent 7.454 of 8.415
profiled seconds in 132 calls to the existing full manifest loader. Its fixture
refreshed all 138 retained contract versions separately, even when they depended
on the same case, source file and definitions. The ordinary fixture scope has 93
manifests. Repeated catalog validation, path resolution and shared-source
hashing dominated this test; instruction execution was not involved.

The actual structural evaluator showed the same opportunity at smaller scale:
14 full catalog loads, 14 case-definition loads, 1,919 Python opens and 756
SHA-256 calls per warm evaluation. Thirteen ordinary active contracts each
reloaded the full catalog, in addition to the catalog owner's initial load.
The five managed observations also repeated shared source hashing. In the
initial structural profile, catalog loading accounted for 0.866 of 1.159 seconds.

Historical validation had a separate measured cost: 995 subprocesses per
invocation, mostly Git, and 249 individual `History.read` calls. Eight source
applicability comparisons consumed approximately 1.29 profiled seconds. Original
producer replay, receipt checks and negative controls also contribute to its
cost and remain unchanged.

### Implemented improvements and authority

`qualification_observations.owner_identities_many` reads the unique current
source scopes and case-owned definitions once within one operation. The
existing evaluator assesses each active contract against those facts. It still
validates every contract, baseline, case relationship, comparison policy,
required configuration and outcome. Only source identities and parsed case
facts are shared; no successful validation or evidence outcome is cached.
Returned facts are caller-owned, and every later invocation rereads the owners,
including after failures, missing files, dirty edits or a changed contract.

The accounting fixture uses the same bounded helper to initialize its isolated
**synthetic** current contracts after copying all dependencies. Individual
mutation/evaluation calls remain fresh. This does not rewrite the authoritative
historical contracts or reduce the existing assertion set.

`evidence_revisions.compare` retains committed-revision and absent-path checks,
then reads the present source payloads together through the existing
`History.read_many` owner. The current operation owns the returned immutable
bytes; `History` retains no cache. Missing or malformed objects still fail closed.
Per-path object existence queries remain; historical receipt and producer
validators were not rewritten to obtain a larger headline speedup.

No persistent cache, evidence database, new registry or competing evaluator was
introduced. Artifact parsing and historical validation are still performed by
their existing owners on each invocation. These profiles do not justify caching
successful historical decisions, traversals or receipt validations across runs.

## Before/after measurements

Durations are medians of three independently started executions on this host.
The complete range is retained to show variation rather than presenting one
favorable sample.

| Workload | Before median (range), seconds | After median (range), seconds | Change |
| --- | --- | --- | --- |
| Existing 76 accounting tests, no tracing | 82.809 (81.572–85.001) | 9.885 (9.641–9.941) | 88.1% lower |
| Structural evaluation and report serialization, audit counters | 0.455 (0.383–0.516) | 0.181 (0.163–0.186) | 60.3% lower |
| Full historical evaluation and report serialization, audit counters | 4.348 (3.996–4.580) | 3.421 (3.357–3.454) | 21.3% lower |

The large accounting-suite improvement includes eliminating redundant synthetic
fixture construction. It is not presented as a comparable reduction in every
production qualification command. The smaller actual evaluator improvements
are measured independently.

| Warm instrumented operation | Before | After |
| --- | ---: | ---: |
| Structural median duration, cProfile + audit | 1.104 s | 0.340 s |
| Structural Python opens | 1,919 | 258 |
| Structural full manifest loads | 14 | 2 |
| Structural selected SHA-256 calls | 756 | 223 |
| Structural subprocesses | 0 | 0 |
| Historical median duration, cProfile + audit | 6.218 s | 4.990 s |
| Historical Python opens | 2,048 | 387 |
| Historical subprocesses | 995 | 777 |
| Historical individual committed-byte reads | 249 | 138 |
| Historical batched committed-byte reads | 0 | 5 |

The two remaining catalog loads have distinct existing consumers: case
inventory construction and the observer's validation operation. Sharing mutable
results between those owners would require a broader contract change; it was
not necessary for this bounded improvement.

Peak process RSS for independent structural runs was 25,148–25,152 KiB before and
23,680–23,800 KiB after. Full historical runs were 28,044–28,356 KiB before and
28,276–28,412 KiB after. These small differences do not establish a memory
regression or a scalable memory improvement. Accounting-run RSS was
27,016–32,044 KiB before and 26,400–27,412 KiB after. Resource sampling here is
informational and is not a CI acceptance threshold.

## Synthetic scaling experiments

The profiler clones validation records in memory only, marks every scaling
report `synthetic_only: true`, and never writes the authoritative registry.
These records supply no semantic observations or qualification evidence.

Three repetitions at 1×, 4× and 16× measured separate dimensions. Claim growth
clones form identities and their obligation associations while reusing the same
18 active observation contracts. Historical-contract growth adds inactive
synthetic copies while keeping active observations fixed. Observation-accounting
growth duplicates obligation/configuration requirements within each existing
form: it tests evaluator and report cost, not additional semantic diversity.

| Synthetic dimension | Measured after sizes | Median durations, seconds | Serialized report bytes |
| --- | --- | --- | --- |
| Claims | 26 / 104 / 416 | 0.133 / 0.218 / 0.492 | 1,620,926 / 6,423,551 / 25,635,827 |
| Retained contracts | 143 / 572 / 2,288 | 0.141 / 0.322 / 1.056 | 1,620,926 at each size |
| Obligation/observation accounting | 139 / 556 / 2,224 | 0.138 / 0.165 / 0.429 | 1,620,926 / 5,272,655 / 19,881,035 |

At these tested sizes, growth is consistent with fixed overhead plus roughly
linear work. The samples are too few and too bounded to prove an asymptotic
complexity result. The 1×/4× observation timings before the change were noisy;
those nonmonotonic samples are retained, not fitted away. Within-form association
membership scans can become superlinear if both the obligations and the number
of associations grow much further; this experiment does not claim otherwise.

Report memory is the visible remaining scaling cost. At 416 claims, the compact
JSON output is 25.6 MB and process high water is 81,280 KiB. The 2,224-obligation
case produces 19.9 MB and reaches 67,572 KiB. At 2,288 retained contracts with the
same active claims, output stays 1.62 MB and RSS is 30,840 KiB. Historical records
still receive structural validation; inactive history does not multiply live
observation hashing or detailed execution-report rows.

Input-vector and execution-evidence volume scaling belong to the accompanying
campaign experiments; these structural copies must not be counted as generated
or executed guest inputs.

## Evidence volume and remaining costs

The retained CPU research directory inventory is recorded in
[`performance/evidence-volume.json`](performance/evidence-volume.json): CPU.3a/c,
CPU.3d, CPU.3e and CPU.3e.1 together contain 102 non-bytecode files and 17,397,510
retained bytes. Their 30 ZIP archives describe 77,997,931 uncompressed member
bytes. This is a storage inventory, not a claim that a single accounting command
read or decompressed every byte.

The unchanged structural report is 1,620,926 compact JSON bytes. Detailed
historical output grows from 2,882,844 to 2,921,889 bytes because the actual dirty
source applicability context is retained. Report serialization intentionally
keeps per-obligation, per-configuration evidence and reasons. Campaign
compression/deduplication measurements are reported separately; reducing output
to aggregate pass counts would lose required evidence.

The remaining historical subprocesses largely belong to immutable source and
producer validation. Repeated proof replay and negative controls remain
necessary under their current contracts. Future work can profile those owners
and consider a bounded validated snapshot API, but a persistent successful-result
cache is not justified by this experiment.

## Correctness controls and transitions

All original 76 accounting controls still pass. Ten additional controls mutate
real temporary files and verify one-operation source sharing, dirty edits,
missing/restored sources, invalid/repaired manifests, changed inputs and reference
dependencies, changed source scope, changed comparison/observation policy,
returned-result mutation and a different root/configuration. No result is reused
between these invocations.

Two new Git controls execute against temporary real repositories. They verify
batched byte retrieval, a moved target ref, comparison at a different exact
revision, a previously successful Git object subsequently removed, and recovery
after that object is restored. Missing objects remain unknown evidence rather
than unchanged source. Existing changed/absent-path, unavailable-revision and
shallow-history controls remain in force.

Five explicit managed v5 contracts bind the changed evaluator, observation helper
and historical-preservation test. The original 138 contract objects are byte-for-
byte equivalent JSON objects; none is refreshed or removed. Five form transitions
and five observer transitions record exact old/new digests and reasons. Current
counts are **26 claims, 139 obligations, 143 retained contracts, 18 active
contracts**. All 18 active source scopes match. See the retained
[transition record](performance/contract-transitions.json).

These source transitions do not qualify a larger input domain, erase the four
original opaque incoming-RDI supplemental failures, replace fresh CPU.3c v3
requirements, or supply native Dev/Sanitize/hosted evidence. No production
instruction semantics, capability admission, MEM/EXEC/CONC behavior or runner
allocation changes occur in this performance work.

Focused validation executed here: 76 accounting tests; 10 new snapshot controls;
110 managed-evidence tests; 64 of 65 evidence-adapter tests (one pinned-toolchain
availability skip); 15 of 16 dependency controls (one executed-reference
availability skip); and 14 Git mechanism controls. The 13 unrelated retained
RTP-history controls were unavailable in this clone. The broader task validation
may provision the missing reference tools and records its own actual outcomes;
these earlier skips remain accurately reported. `git diff --check` passes.

## Reproduction and cost policy

Run the profiler explicitly. It is not a new hosted job or default large
campaign. Example Linux commands from the repository root:

```sh
python -B docs/research/cpu3f-campaigns/profile_accounting.py \
  --workload structural --repeat 4 --profile \
  --output build/tmp/cpu3f-structural-profile.json
python -B docs/research/cpu3f-campaigns/profile_accounting.py \
  --workload history --repeat 4 --profile \
  --output build/tmp/cpu3f-history-profile.json
python -B docs/research/cpu3f-campaigns/profile_accounting.py \
  --workload structural --scale-dimension contracts --scale 16 --repeat 3 \
  --output build/tmp/cpu3f-contract-scale.json
```

For independent executions, invoke the command three times with distinct output
paths and no `--repeat`. The exact initial untraced accounting probe is retained
as `performance/initial_probe.py`, together with its original samples and
representative cProfile text. Scripts and source identities are recorded in the
results; no historical measurement is relabeled with a later producer.

The structural and focused controls fit ordinary development and the existing
Linux quality allocation. Historical/source/transition validation remains its
existing responsibility. Extended scaling/profile commands are opt-in; no
macOS execution was repeatedly requested for timing samples, and no native or
hosted obligation is weakened by a cheaper workload tier.
