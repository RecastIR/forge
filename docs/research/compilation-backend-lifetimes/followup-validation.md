# BUILD.1a.1 compatibility and evidence qualification

This follow-up corrects the ordinary compilation consumers' interpretation of
the BUILD.1a profile stream and strengthens independent verification of the
retained paired experiment. The accepted production ownership implementation is
unchanged. This report distinguishes historical measurement revisions, the
published implementation, and the later validator implementation.

**The corrected consumers and retained evidence pass at source checkpoint
`ff12dd362735be6103924b4bde3432d5317d94a3`.** The ordinary portable smoke completes
all three selected object/IR cells. All four historical outcomes, sixty original
object compilations and ten IR invocations retain their expected interpretation.
The original numerical comparisons are unchanged. Existing native CI completed
useful individual suites but failed overall; the separate bounded native
comparison has been requested and is reported below by its actual observed state.
**Full native qualification is incomplete:** the bounded run is queued, and no
current native resource or CLI calibration result is available at this checkpoint.

## Revisions and retained source

| Role | Exact revision or identity |
| --- | --- |
| Reviewed BUILD.1a revision | `8efa3307867146addccae84a14b8872cbf441609` |
| Latest PR #80 head when this follow-up began | `1274cd8a4322d7414f7799fd6c533cfb5f4f716f` |
| Original paired baseline | `7cfd438fa77baa7feff14261b03a206b8738ffe5` |
| Original measured candidate | `22702b812bb3fee7601e657c45c53b39d4786cc5` |
| Published BUILD.1a implementation | `115051746dd08de4f651d7d1724171ae62a23fac` |
| Complete tree shared by measured and published implementations | `7bbc62270a88f4a4e79303768480ca7084d52e9d` |
| Follow-up validator checkpoint | [`ff12dd362735be6103924b4bde3432d5317d94a3`](https://github.com/RecastIR/forge/commit/ff12dd362735be6103924b4bde3432d5317d94a3), tree `7fa73b883900a9e661f43d025d91a2ef4a00ca85` |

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

The [execution receipts](followup-validation/execution-receipts.json) retain
exact commands, exit codes, streams and validator dependency identities at
`ff12dd3`. Every checked dependency matches that committed revision before and
after replay. The historical regression suite passed 2/2, including rejection of
a consistently reduced substitute for the original hosted matrix. Preliminary
dirty-tree results remain separate scratch observations and are not relabeled.

| Original capture | Required retained interpretation | Final replay |
| --- | --- | --- |
| BUILD.0 `2eeb9ebf71a980068490abc70602b061ef30b84e` | Canonical historical measurements remain qualified | [Passed, exit 0](followup-validation/build-0-2eeb9eb-verification.json) |
| BUILD.0 `177c453b4dca0a7f27564e66b593a573ac11a276` | Original ESRCH observer failure remains a verification failure | [Expected failure retained, exit 1](followup-validation/build-0-177c453-verification.json) |
| BUILD.0 `673631e7b10f39d49969e6c7e7625307581adc48` | Original EPERM observer failure remains a verification failure | [Expected failure retained, exit 1](followup-validation/build-0-673631e-verification.json) |
| BUILD.0 `a36f45fc547cafec611944129648a08d11ed9e95` | Separate final observer qualification remains valid | [Passed, exit 0](followup-validation/build-0-a36f45f-verification.json) |
| BUILD.1a measured `22702b8`, native-object evidence from Linux | 60 successful compilations; 30 exact object/count pairs; 30 applicable candidate release sequences | [Passed, 60/30/30/30](followup-validation/object-verification.json) |
| BUILD.1a measured `22702b8`, retained IR | 10 successful invocations; five exact byte/count pairs | [Passed, 10/5](followup-validation/ir-verification.json) |

Each historical capture retains its complete 42-workload, 188-compilation-cell
matrix and 24 successful calibration cells. The final observer qualification
still checks the original terminal drain observations, separately from the
canonical resource measurements. The [numerical comparison](followup-validation/canonical-numerical-comparison.json)
finds exact equality of the canonical BUILD.0 groups, all large-application
scenario records and status counts. The original BUILD.1a paired comparisons
also match exactly. Thirteen original source/evidence artifacts, including all
four historical archives, the object/IR archives and the measured-source bundle,
match their starting-head bytes before and after these checks.

The original Linux evidence and numerical conclusion remain historical results:
the experiment did not demonstrate a material parent-residency reduction.
Revalidating those observations does not turn them into native macOS execution
or a new resource measurement. No original raw stream, archive, object, IR file
or measurement receipt was edited.

## Current ordinary consumer smoke

The [committed local smoke](followup-validation/portable-current-ff12dd362735.json)
passes all three selected cells: O0 object, O2 object and O0 IR-only. It uses the
ordinary `run.py`, raw parser, source contract resolver and `summarize.py` path;
all three completed owner-release sequences validate. Its
[raw archive](followup-validation/portable-current-ff12dd362735.tar.xz) retains 36
files and SHA-256
`41cd3e6a337638a82222456ed5cd04dd72b206ee7ee2c9910cfa2509d438dd30`.
Clean source state was checked during capture before these derived reports were
written. The Linux x86_64 experiment establishes portable consumer compatibility;
it does not satisfy the native CLI executable or calibration contract.

The bounded native workflow separately selects `large-body-1000`, one O0 and
one O2 ordinary driver compilation, followed by the existing three-repetition
CLI calibration. Its twelve cells cross profiling on/off and external sampling
on/off. The actual `forge lift --executable` CLI runs, and the ordinary summary
independently processes its raw records. The existing calibration contract
requires three repetitions for each selected calibration input; its original
workflow hashes and full BUILD.0 matrix remain unchanged.

## Native CI observations and bounded comparison

Read-only observations are retained in
[the initial snapshot](followup-validation/ci-initial.json),
[the completed native review](followup-validation/native-ci-1274cd8.json) and its
[raw archive](followup-validation/native-ci-1274cd8.tar.xz). The selected four
downloaded Actions artifact ZIPs match their API SHA-256 digests. The archive also
retains decoded job logs and the API inventory. The path-reproduction receipts
are retained in the separate local-validation archive below.
Raw timestamps are UTC. Native execution capacity was concretely available;
no account restriction or billing failure was established.

| Source / workflow run | Native job | Observed state and scope |
| --- | --- | --- |
| Reviewed `8efa330`, [Forge CI 48129857961](https://github.com/RecastIR/forge/actions/runs/48129857961) | `macos-presets` 147703007848 | Acquired macOS 26 ARM64; canceled during preset setup before build/test qualification |
| Same reviewed run | `macos-sanitize` 147703225482; `macos-dev` 147703225542 | Canceled without completed native test steps |
| Starting `1274cd8`, [Forge CI 48131596715](https://github.com/RecastIR/forge/actions/runs/48131596715) | `macos-sanitize` 147709642970 | Failed overall: 58/62 CTests passed, four failed, none skipped |
| Same starting-head run | `macos-presets` 147709453351 | Release, Xcode Debug, Xcode Release and layout passed; lint failed at analysis ownership validation |
| Same starting-head run | `macos-dev` 147709643218 | Subsequently canceled with no completed steps; cause not exposed by the API response |
| Follow-up `ff12dd3`, [bounded native run 48141205585](https://github.com/RecastIR/forge/actions/runs/48141205585) | `qualify` 147743028911, workflow 445982212 | Requested once by the research-branch push; still queued with no steps or artifact at 14:42:18 EST on 2026-12-08 |

The completed preset producer records macOS 26.7.2, image `20261130.0538.1`,
Xcode 26.6, AppleClang 21, SDK 26.5 and LLVM 23.1.5. The tested PR merge is
`98d2e293d921fd629a8d24b55f311a4c99c98f56`; a retained GitHub comparison reports no
file differences from PR head `1274cd8`. The
[Git commit metadata](followup-validation/native-tested-merge-98d2e29.json)
also confirms that both share the complete tree
`014e710946e9c03b0fd4245b86793617166ecaf2`. Between that head and `ff12dd3`, the
compiler, CLI, runtime and selected native test source scopes differ only in the
corrected `input_lifetime` test expectation described below.

Completed sanitizer passes include `lift_contract`, `lift_command`,
`backend_lifetime`, `executable_contract`, `executable_object`,
`executable_readiness`, `native_executable` and the function-level `differential`
suite. They retain actual native compilation/execution and owner/failure checks
within their registered scope. The overall sanitizer job failed; its independent
Debug fixture comparison was skipped after the Windows fixture dependency
failed. No separate native LeakSanitizer qualification was established.
Cancellation and queueing are distinct from these technical outcomes. Existing
runs were observed without manual reruns.

The later [final job-state snapshot](followup-validation/ci-final-1274cd8.json)
retains the Dev cancellation while confirming that PR #80 still pointed to
`1274cd8`. It establishes neither a native Debug pass nor an account restriction.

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
residency before the backend, sampled process-group RSS observations, wall time,
native linking intervals and temporary-storage samples. Native outputs and
bounded applicable execution receipts are retained separately from timed
compilation. Dense DAG runtime execution is not used as a finite-duration
semantic probe. Two repetitions support only descriptive observations; no RSS
improvement is required and no allocator reclamation policy is introduced.

The [native request record](followup-validation/native-request-ff12dd3.json)
binds the one launched run to source `ff12dd3`, baseline `7cfd438`, the exact
workflow, branch, run and job identities. Its resource and ordinary native CLI
results remain pending. The [final pending observation](followup-validation/native-pending-ff12dd3.json)
retains the run, job and artifact API responses at 14:42:18 EST on 2026-12-08
(19:42:18 UTC in the raw record): the run and job are queued, no steps are reported,
and the artifact list is empty. No queue cause is exposed. The one requested run
continues on its research branch; no rerun or further allocation was requested.
This observation establishes neither a native failure nor a native pass. Full
native qualification, the bounded resource comparison and current native CLI
profile-on/off calibration remain incomplete at this checkpoint.

The completed old sanitizer passes do not
establish success of the corrected aggregate, the canceled Debug job, blocked
full-platform lint or skipped independent references. Portable sanitizer success
does not establish native or leak qualification.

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

## Native temporary-path test correction

The old native sanitizer run exposed an additional test expectation error in
`input_lifetime`: it expected the original temporary-directory spelling to equal
the current working directory after `chdir`. On macOS, an alias such as `/var`
can resolve to a different absolute prefix. The exact failing assertion was
reproduced on Linux with the unchanged Release test executable and a symlinked
`TMPDIR`; it exited 1 with `detached identity lost the captured input spelling`.

The narrow correction captures `fs::current_path()` after changing directory and
joins it with the original literal `other/link/../app.exe` spelling. The test
still requires the original input spelling, its unnormalized symlink and `..`
components, released file descriptor, physical alias protections and preserved
output bytes. `PublicationIdentity` and production path behavior were not
changed. The corrected test passes both ordinary and symlinked temporary roots
in Release, Debug and local ASan/UBSan: six successful invocations. Its exact
tested source hash matches `ff12dd3`. The original native failure remains a
failure; the corrected native case needs the subsequent CI observation.

## Validation and reproduction

The [local check record](followup-validation/local-checks.json) and
[22-file archive](followup-validation/local-checks-ff12dd362735.tar.xz) retain
exact commands, outcomes, source identities and the before/after path
reproduction. Their scope distinguishes prepared-source checks from final
committed-checkpoint smoke/replay.

| Local check | Observed outcome |
| --- | --- |
| Summary and evidence-consumer suite | 188 tests passed |
| Ordinary harness controls | 20 tests passed |
| Paired provenance/lifetime controls | 28 tests passed |
| Retained IR controls | 11 tests passed |
| Bounded native capture controls | 13 tests passed; these controls do not execute Darwin code |
| Instruction qualification and coverage controls | 70 and 47 tests passed |
| Structural qualification against `origin/main` and hosted-Linux analysis ownership | Passed |
| Prepared-source Release CTest | 11/11 passed, including fixture prerequisite and evidence consumers |
| Prepared-source Debug and ASan/UBSan CTest | 7/7 passed in each configuration |
| Corrected input-path test, normal and aliased temporary roots | 6/6 passed across Release, Debug and local ASan/UBSan |
| Configured static analysis of the corrected input test | Whole-unit and changed-line phases passed at `ff12dd3` |
| Final pinned whole-tree `make format-check` | Passed at `ff12dd3` |
| Full local `make lint` and lint provisioning | Blocked before analysis; failure logs retained |

The 11/7/7 CTest runs preceded the later path-expectation correction; the six
focused checks exercise that final test change. The local sanitizer run used
`ASAN_OPTIONS=detect_leaks=0` and the installed LLVM library's no-RTTI-compatible
flags, preserving the original container leak inspection limitation. The
corrected input test also passed the existing configured `cmake/lint.py`
whole-unit and changed-line analysis without a suppression. Full lint
required the configured dependency integration; its provisioning attempt
rejected the unavailable pinned build environment. The repository's Linux lint
configuration supports native ARM64, while this host is x86_64. Native full
analysis remains a distinct CI obligation. No sanitizer default or static
analysis ownership gate was weakened.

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
