# CPU.3f qualification accounting scalability

## Comparable baseline and method

The implementation baseline is `7fce6b2d246a72bc553bd00d5039f58a62e62135`,
containing merged CPU.3e.1. Before and after measurements use the same **76
accounting tests, 26 claims, 139 obligations, 138 retained observation contracts
and 18 active observation contracts**. The five required managed contract
successors were appended only after matched measurements. The preliminary branch
inventory had 143 retained contracts and still 26/139/18
claims/obligations/active contracts. Those measurements remain attached to that
source and inventory; they are not results from the later merged tree.

Before publication, main advanced to
`b06c66cd9e666cdee283a2a3d5b68b6f16344db0`, accepting CONC.2a, MEM.2b.1 and
REC.1a. Its inventory has 156 retained contracts, including accepted ordinary
successors and managed v5 contracts. CPU.3f preserves every accepted contract
and transition and adds five managed v6 successors for its two changed
accounting owners. The reconciled inventory has **26 claims, 139 obligations,
161 retained contracts and 18 active contracts**. The separate
[`main-reconciliation.json`](../validation/main-reconciliation.json) records
exact old/new identities; final-main checks belong to the validation directory.

The measurement host is Linux 6.18.64 x86-64, glibc 2.41, Python 3.12.16,
Git 2.56.1, AMD EPYC 9V74 (nine CPUs visible and available to this process).
No compiler/native execution is part of these accounting workloads. CPU-heavy
builds were held until comparable measurements completed. This is a shared
execution environment, not an isolated benchmark machine.

Each JSON record retains the source revision, actual dirty/untracked working
tree, inventory counts, complete association/baseline digests, and SHA-256
identities of the changed accounting owners. The after code was measured as
explicitly dirty source at the same baseline, before publication; it is not
relabeled as code committed at that baseline. The matched inventory hashes are:

| Input | SHA-256 |
| --- | --- |
| Associations | `af369a03744d613c20f4cca07d4bab54db2d491ac08219c1086f3fa9884b4a02` |
| Qualification baseline | `99d2acf656468c321fd3cfd7991b2ee04c196f03bf2a59aedb39ab6b5e66f1fb` |

`profile_qualification.py` is an explicit local measurement command. It counts
Python audit events for file opens and subprocess creation, and SHA-256
constructor calls/input bytes. Opens include reads and writes; they are not an
OS block-I/O count. Incremental `hasher.update` bytes and subprocess-internal
file operations are outside these counters. Peak RSS is the measuring process's
high-water value, cumulative across same-process samples, not a simultaneous
process-tree total. Those limitations are also retained in `retention.json`.

Three samples run in one interpreter: the first includes workload imports, and
the next two repeat full validation without retaining a source/result cache.
Separately, three fresh interpreters run the structural workload and three run
the full historical workload. Their parent-measured wall times include interpreter
startup and report publication. No filesystem-cache flush was attempted: a fresh
process does not imply cold disk caches. cProfile samples are labeled and must
not be mixed with unprofiled times.

## Findings and bounded improvements

The original suite made **575,423 SHA-256 constructions over 2,368,250,729
constructor-input bytes** and about **561,000 opens**, but only **11 subprocesses**
per sample. The cProfile run attributes 133.4 of its 172.9 seconds to the 28
observation-test setups. They refreshed every retained contract independently,
repeating catalog validation and hashing shared source files. There were 4,118
complete manifest-catalog parses. This identifies a real test-fixture scaling
cost; it does not establish that the earlier CPU.3c/3d/3e durations measured on
different hosts were one comparable regression series.

The actual structural evaluator also reread the ordinary catalog for each of
its 13 ordinary active observers: 14 catalog loads including the initial owner
catalog. Those loads consumed 0.597 seconds in the first 0.988-second profiled
structural sample. Full historical inspection separately created 995
subprocesses; source-identity comparison consumed 0.772 profiled seconds.

The implementation therefore makes two narrow changes:

1. `qualification_observations.owner_identities_many` reads one operation's
   shared source identities and catalog/definition data once. `evaluate` uses
   this batch for its active contracts; hermetic test setup uses it for one
   fixture's retained contracts. Every result retains the individual contract's
   source scope and configurations. Each new call rereads current files. No
   execution result, successful validation, failed validation or relationship
   decision is memoized.
2. Historical file applicability uses the existing `History.read_many` owner.
   Its explicit `allow_missing` mode distinguishes a path absent from the
   committed tree (changed applicability) from a missing Git object (unknown
   history). The batch is checked completely before returning an immutable
   mapping. Movable refs are resolved for the invocation; no ref or blob result
   persists in the history reader.

Historical contract shape checks, baseline digests, old/new transition checks,
evidence adapters and independent producer replay still run. The measured
opportunity does not justify a persistent cache, caching successful validation,
changing reference-instance ownership or relaxing any qualification requirement.

## Before and after

Each range below contains three same-process samples. The suite has audit/hash
instrumentation but no cProfile; structural and historical rows additionally
have cProfile enabled in both before and after runs.

| Workload | Before median (range), seconds | After median (range), seconds |
| --- | ---: | ---: |
| Existing 76 accounting tests | 61.958 (59.578–65.351) | 5.751 (5.736–5.772) |
| Structural accounting, profiled | 0.771 (0.762–0.988) | 0.243 (0.240–0.352) |
| Full historical accounting, profiled | 4.066 (4.031–4.161) | 3.076 (2.924–3.150) |

| Workload | Opens, before → after | SHA-256 constructors, before → after | Subprocesses, before → after |
| --- | ---: | ---: | ---: |
| Accounting suite | 561,122 → 34,042 | 575,423 → 52,136 | 11 → 11 |
| Structural | 1,919 → 258 | 2,249 → 600 | 0 → 0 |
| Historical | 4,033 → 1,731 | 5,728 → 4,073 | 995 → 672 |

Counts above use the third repeated sample to exclude initial module import
opens. SHA-256 constructor-input volume falls from 2.368 GB to 214.039 MB for
the suite, 12.211 MB to 4.202 MB for structural accounting, and 24.655 MB to
16.652 MB for historical accounting. Suite process peak RSS is 32,404 KiB before
and 32,816 KiB after; the optimization trades a small bounded snapshot for much
less repeated I/O and hashing. It is not a memory-reduction claim.

The independent-process observations confirm the direction without cProfile:

| Workload | Before median wall including startup | After median wall including startup |
| --- | ---: | ---: |
| Structural | 0.529 s | 0.307 s |
| Full historical | 2.909 s | 2.164 s |

The substantial remaining historical cost is independent historical producer
replay, negative-control execution, per-receipt validation, Git tree/revision
queries and deep copies in those controls. They are retained requirements,
not reusable positive qualification assertions. Remaining suite time includes
real temporary file copying, fixture mutations, complete baseline validation
and the 76 test bodies.

## Explicitly synthetic scaling

`--workload synthetic` constructs temporary in-memory inventories. It never
writes the authoritative registry or imports these records as semantic evidence.
The case/form scaling data use the existing test-only accounting definitions;
historical scaling appends inactive copies with distinct synthetic identities
and keeps the same 18 active observers. Each point has three samples.

| Dimension | Sizes | After median evaluation seconds |
| --- | --- | --- |
| Active synthetic claims | 1 / 16 / 64 / 256 | 0.000176 / 0.001079 / 0.004029 / 0.018701 |
| Required observations in one synthetic claim | 2 / 16 / 64 / 256 | 0.000170 / 0.000283 / 0.001040 / 0.005084 |
| Retained historical contracts | 138 / 276 / 552 / 1,104 | 0.058532 / 0.099591 / 0.172039 / 0.299990 |

These bounded ranges show roughly linear growth plus fixed overhead, with a
modest superlinear component at the largest claim/observation points. They do
not establish an asymptotic bound or whole-ISA scale. Historical-contract
validation remains live; its source-read cost no longer grows with copies of
the same historical dependencies in test setup. Input-vector and execution
evidence-volume scaling belong to the separate executed campaign pilot.

## Correctness and contract preservation

Ten new snapshot/evaluator controls cover real temporary same-size/same-mtime
source edits, changed inputs and definitions, removed/repaired dependencies,
invalid/repaired JSON, distinct roots, changed comparison/observation contracts,
changed outcomes, absent O2 evidence and additional required configurations.
They demonstrate rereading after both success and failure. Existing accounting
tests retain their original 76 test bodies and their real mutation assertions.

Three added history controls exercise batching at exact commits, actual source
removal and new commits, optional absence followed by availability, missing
objects, incomplete batch responses and a subsequent successful read. The full
28-test shared history suite also replays original RTP evidence, including its
historical failure and later follow-up. The original CPU.3a 27-test historical
suite and 65-test evidence-adapter suite pass without skips (the latter uses
pinned Unicorn 2.1.4). The accounting suite passes again with the final
preliminary 143-contract registry; all 18 active source assessments were
unchanged at that source. These results precede reconciliation with later main.

The final five managed v6 successors change only the hashes of
`qualification.py` and `qualification_observations.py` relative to the accepted
main v5 bodies. All 156 accepted contract bodies, including the original 138,
and all accepted historical transitions remain unchanged. Five form-projection
changes and five observer transitions bind the exact old/new identities.
Definitions, input domains, comparison policies, all 139 obligations and all
18 named hosted requirements remain. Historical receipts are not relabeled
under these new contracts, and no missing native/hosted cell is filled by these
measurements.

Broader premerge validation found one test-integration defect: the dependency
preservation control asserted that managed v4 was still active after the draft
v5 transition. Its initial 15 failing subtests are retained. A narrow correction
pinned the v4 history and resolved the active successor by case; all 16 tests
then passed. Accepted main independently includes the same correction, so the
merge takes its exact test contents. The final source has no CPU.3f-specific
change to that test. This was a test expectation defect, not a production
semantic discrepancy. The preliminary branch v5 identities are not substituted
for accepted main's different v5 identities.

`final-structural-report.json.gz` retains the complete **premerge 143-contract**
structural result, not just aggregate pass counts. Its original name and payload
are preserved; it is not the final-main report. `retention.json` records payload
sizes and digests. Final-main structural validation is retained separately under
`../validation/`.
The retained metric JSON and complete report total **2,426,770 uncompressed
bytes**; individually lossless-gzipped they total **116,028 bytes**. Only the
large complete report is stored compressed; small metric files remain directly
readable. These are accounting measurements, not instruction-execution evidence.

## Reproduction

Run from the repository root. Keep other CPU-heavy jobs idle for comparisons;
use the same inventory and record the actual source state rather than silently
updating the measured baseline. Large profiling is opt-in and adds no hosted job.

```sh
python3 -B tests/differential/profile_qualification.py --workload suite --repeat 3 --output build/tmp/accounting-suite.json
python3 -B tests/differential/profile_qualification.py --workload structural --repeat 3 --profile --output build/tmp/accounting-structural.json
python3 -B tests/differential/profile_qualification.py --workload historical --repeat 3 --profile --output build/tmp/accounting-historical.json
python3 -B tests/differential/profile_qualification.py --workload synthetic --repeat 3 --output build/tmp/accounting-synthetic.json
python3 -B tests/differential/test_qualification_scalability.py
python3 -B docs/research/test_evidence_revisions.py
```

For independent-process samples, invoke the same command with `--repeat 1`
three times in separate interpreters and time each complete subprocess. The
historical workload requires the original producer revisions; missing revisions
remain missing evidence and are never replaced by current files. There is no
native/sanitizer measurement in this accounting assessment.
