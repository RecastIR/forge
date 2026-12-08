# BUILD.1a.1 compatibility and evidence qualification

This follow-up corrects the ordinary compilation consumers' interpretation of
the BUILD.1a profile stream and strengthens independent verification of the
retained paired experiment. The accepted production ownership implementation is
unchanged. This report distinguishes historical measurement revisions, the
published implementation, and the later validator implementation.

**Evidence publication is in progress.** The final validator checkpoint,
committed portable smoke receipts, and independent replay outputs will be added
after that checkpoint is published. Preliminary checks do not claim that the
starting revision contains the new validator code. Native jobs are reported by
their observed state; a queued or running job is not a passing qualification.

## Revisions and retained source

| Role | Exact revision or identity |
| --- | --- |
| Reviewed BUILD.1a revision | `8efa3307867146addccae84a14b8872cbf441609` |
| Latest PR #80 head when this follow-up began | `1274cd8a4322d7414f7799fd6c533cfb5f4f716f` |
| Original paired baseline | `7cfd438fa77baa7feff14261b03a206b8738ffe5` |
| Original measured candidate | `22702b812bb3fee7601e657c45c53b39d4786cc5` |
| Published BUILD.1a implementation | `115051746dd08de4f651d7d1724171ae62a23fac` |
| Complete tree shared by measured and published implementations | `7bbc62270a88f4a4e79303768480ca7084d52e9d` |
| Follow-up validator checkpoint | Pending source checkpoint; record exact committed dependency identities with the final derived reports |

The retained [measured-source bundle](measured-source-22702b8.bundle) restores
the original measurement commit relative to the baseline. Its SHA-256 is
`82ee34e660128fe899cd8f3ab3a66e4985df63ab7273b8ab810abe46dd12ea61`.
The measured and published commits have different commit metadata and the same
complete Git tree. Neither the raw capture nor its producer revision is
relabeled. Replay checks the bundle, both historical commits, their parent/tree
relationship, and the applicable source identities.

## Corrected interpretation

The historical BUILD.0 source and producer hashes remain immutable. A current
compiler must match the reviewed compiler, CLI executor, publication and driver
source identities to select the BUILD.1a observation contract. Unknown producers
and unknown compilation schemas remain unqualified. The original profile record
remains the final compiler record.

The ordinary harness, calibration, summary, verifier, paired object replay and
retained IR consumer use the same lifetime validator. It checks applicable
owners, process identity, outcome, release order, serialization/verification and
backend boundaries, and resource field semantics. Owning native paths require
all three frontend owners to be released before the first external backend
interval. IR-only paths use their actual publication boundary. Borrowed APIs
cannot claim destruction of their caller's owners. Interrupted and failed paths
retain explicit incomplete-instrumentation limitations where no completed
release observation exists.

Independent paired replay derives the source inventory from the historical Git
tree and capture contract, rather than trusting the entries supplied in a
manifest. It verifies the complete source, producer and tool inventories; clean
build command and cache; role, exact command and planned order; immutable input
bytes; retained object bytes; complete compiler counts; and applicable lifetime
observations. It checks available cross-record relationships for unretained
driver and tool binaries without claiming to rehash those absent executables.
Original post-capture declarations and their limits remain visible.

The [retained IR consumer](followup-validation/verify_ir.py) first requires the
full object capture to pass, then binds the ten IR invocations to its exact
sources, binaries, tools and shared input bytes. All five original candidate IR
records contain all three owner releases. Their sparse `subprocess.run` receipts
did not independently retain the process PID, process interval, wait4 or CPU
measurements. Internal profile/lifetime identity and ordering are checked; the
missing independent observer binding remains an explicit limitation.

## Retained evidence replay

The final committed-validator receipts are pending. Preliminary independent
checks preserved all four historical interpretations and the original object
and IR results; their scratch reports explicitly identify changed validator
dependencies and are not presented as committed-checkpoint evidence.

| Original capture | Required retained interpretation | Final replay |
| --- | --- | --- |
| BUILD.0 `2eeb9ebf71a980068490abc70602b061ef30b84e` | Canonical historical measurements remain qualified | Pending committed checkpoint |
| BUILD.0 `177c453b4dca0a7f27564e66b593a573ac11a276` | Original ESRCH observer failure remains a verification failure | Pending committed checkpoint |
| BUILD.0 `673631e7b10f39d49969e6c7e7625307581adc48` | Original EPERM observer failure remains a verification failure | Pending committed checkpoint |
| BUILD.0 `a36f45fc547cafec611944129648a08d11ed9e95` | Separate final observer qualification remains valid | Pending committed checkpoint |
| BUILD.1a measured `22702b8`, native-object evidence from Linux | 60 successful compilations; 30 exact object/count pairs; 30 applicable candidate release sequences | Pending committed checkpoint |
| BUILD.1a measured `22702b8`, retained IR | 10 successful invocations; five exact byte/count pairs | Pending committed checkpoint |

The original Linux evidence and numerical conclusion remain historical results:
the experiment did not demonstrate a material parent-residency reduction.
Revalidating those observations does not turn them into native macOS execution
or a new resource measurement. No original raw stream, archive, object, IR file
or measurement receipt was edited.

## Current ordinary consumer smoke

The committed local object/IR smoke is pending. It uses the ordinary `run.py`,
raw parser, source contract resolver and `summarize.py` path. Portable object and
IR observations can establish those consumers' compatibility but cannot satisfy
the native CLI executable or calibration contract.

The bounded native workflow separately selects `large-body-1000`, one O0 and
one O2 ordinary driver compilation, followed by the existing three-repetition
CLI calibration. Its twelve cells cross profiling on/off and external sampling
on/off. The actual `forge lift --executable` CLI runs, and the ordinary summary
independently processes its raw records. The existing calibration contract
requires three repetitions for each selected calibration input; its original
workflow hashes and full BUILD.0 matrix remain unchanged.

## Native CI observations and bounded comparison

Read-only observations are retained in
[the initial snapshot](followup-validation/ci-initial.json) and
[the latest native snapshot](followup-validation/ci-native-progress.json). Times in those raw
records are UTC. At the latest recorded checkpoint, the existing macOS sanitizer
job was running, establishing that native execution capacity is available.
No account restriction or billing failure was established.

| Source / workflow run | Native job | Observed state and scope |
| --- | --- | --- |
| Reviewed `8efa330`, [Forge CI 48129857961](https://github.com/RecastIR/forge/actions/runs/48129857961) | `macos-presets` 147703007848 | Acquired macOS 26 ARM64; canceled during preset setup before build/test qualification |
| Same reviewed run | `macos-sanitize` 147703225482; `macos-dev` 147703225542 | Canceled without completed native test steps |
| Starting `1274cd8`, [Forge CI 48131596715](https://github.com/RecastIR/forge/actions/runs/48131596715) | `macos-sanitize` 147709642970 | In progress in the native-test action; final results pending |
| Same starting-head run | `macos-dev` 147709643218; `macos-presets` 147709453351 | Queued; final results pending |

The reviewed preset log records macOS 26.7.2 and runner image
`20261130.0538.1`. That observation establishes an acquired runner, not completed
ownership, sanitizer or lint tests. Cancellation and queueing are reported
separately from the technical failures below. Existing runs were observed without
manual reruns.

The new
[bounded native workflow](../../../.github/workflows/compilation-lifetimes-native.yml)
uses the repository's pinned macOS ARM64 setup and Release configuration. Its
push trigger is restricted to `research/build-1a1-native-qualification` and the
new native workflow and runner files. The temporary research branch permits one
native qualification run at the source checkpoint while the existing PR's CI
continues; the final evidence can then be published with one PR update. This one
research allocation is justified by BUILD.1a.1 §9.1 and supplements the unchanged
three ordinary native CI roles. It does not repeat the full BUILD.0 matrix.

The approved plan compares clean baseline `7cfd438` and the committed current
candidate on the five original workload shapes: small body, wide graph, dense
graph, deep graph and large body. Both O0 and O2 run with two alternating
repetitions per role, for forty native compilations. The observer retains parent
residency before the backend, simultaneous process-group samples, wall time,
native linking intervals and temporary-storage samples. Native outputs and
bounded applicable execution receipts are retained separately from timed
compilation. Dense DAG runtime execution is not used as a finite-duration
semantic probe. Two repetitions support only descriptive observations; no RSS
improvement is required and no allocator reclamation policy is introduced.

The new native run has not yet been launched. Native Debug, normal ASan/UBSan,
full-platform lint, reference comparisons and the bounded resource/CLI results
will be reported from the actual jobs and retained artifacts. Portable sanitizer
success does not establish native or leak qualification.

## Existing CI failures and the narrow metadata correction

At `1274cd8`, `quality-linux` job 147709212947 and `windows-fixtures` job
147709212568 failed before the requested native evidence could be qualified.
These are technical validation failures, not unavailable-runner outcomes. The
[retained quality log](followup-validation/current-quality-log.log),
[fixture log](followup-validation/current-fixtures-log.log) and
[source inspection](followup-validation/qualification-stale-inspection.json)
identify two causes:

- `backend_lifetime.cpp` was missing from the analysis ownership manifest. Its
  target and allocation-injection build variant are now assigned explicitly;
  the ownership validator passes.
- The accepted backend-lifetime CTest registration changed
  `tests/CMakeLists.txt`, one of the reviewed ordinary arithmetic observation
  contract inputs. The existing v4 contracts correctly became stale. Explicit
  v5 successors preserve the old contracts and exact previous/replacement
  identity transition. The change concerns test build registration; fixtures,
  expected observations, comparisons and semantic qualification requirements
  are preserved.

For both `ordinary.arithmetic.flag_add.v4` and
`ordinary.arithmetic.shift_dword.v4`, the original CMake input digest was
`8736b5106992acfd7775979125f63578f8f23edeaf136ffe323b881f7c679fff`.
At the observed starting head it was
`57a8d7f004e57360e3c8695281715229b365dc1c4609a852dd1e22213fff56a4`.
The baseline successor records retain the complete reviewed transition for the
final follow-up registration changes. Structural checks support review of that
transition; they do not independently certify guest instruction semantics or
replace maintainer review.

## Validation and reproduction

Focused local checks at the prepared source bytes passed: 188 summary tests,
20 harness tests, 28 paired replay controls, 11 retained IR controls, 70
qualification tests and 47 coverage tests. Structural qualification against
`origin/main`, hosted-Linux analysis ownership and the pinned whole-tree format
check passed. Release CTest passed 11/11; Debug and ASan/UBSan each passed 7/7.
The local sanitizer run used `ASAN_OPTIONS=detect_leaks=0` and the installed LLVM
library's no-RTTI-compatible flags, preserving the original container leak
inspection limitation. Full native lint remains a separate CI obligation.
Exact command and dependency receipts will accompany the committed-validator
results.

From a checkout containing the final validator, restore the original measured
source before replaying its retained captures:

```sh
git bundle verify docs/research/compilation-backend-lifetimes/measured-source-22702b8.bundle
git fetch --no-tags docs/research/compilation-backend-lifetimes/measured-source-22702b8.bundle \
  refs/qualifications/build-1a-measured-source:refs/qualifications/build-1a-measured-source

python3 -B tests/benchmarks/compilation/test_historical_evidence.py
python3 -B tests/benchmarks/compilation/test_profile_compatibility.py
python3 -B docs/research/compilation-backend-lifetimes/test_replay.py
python3 -B docs/research/compilation-backend-lifetimes/followup-validation/test_ir_replay.py
```

Extract the original object and IR archives into distinct fresh directories
outside the retained source artifacts. Then run:

```sh
python3 -B docs/research/compilation-backend-lifetimes/replay.py \
  --capture /absolute/extracted-object-capture --history . \
  --output /absolute/object-verification.json

python3 -B docs/research/compilation-backend-lifetimes/followup-validation/verify_ir.py \
  --capture /absolute/extracted-object-capture --ir /absolute/extracted-ir-capture \
  --history . --output /absolute/ir-verification.json
```

The reports record their complete repository-local validator dependency hashes,
the validation checkout revision, committed dependency hashes, and whether those
dependencies match that revision. Changes to unrelated derived reports do not
invalidate that dependency identity. Missing historical Git data remains an
explicit failure; replay does not reconstruct an absent producer from a current
working file.
