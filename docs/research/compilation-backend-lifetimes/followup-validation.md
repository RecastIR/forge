# BUILD.1a.1 compatibility and evidence qualification

This follow-up corrects the ordinary compilation consumers' interpretation of
the BUILD.1a profile stream and strengthens independent verification of the
retained paired experiment. The accepted production ownership implementation is
unchanged. This report distinguishes historical measurement revisions, the
published implementation, and the later validator implementation.

**The evidence corrections pass; full native qualification remains incomplete.**
The original retained captures and portable smoke passed at source checkpoint
`ff12dd362735be6103924b4bde3432d5317d94a3`. The completed bounded native run at that
checkpoint produced forty successful compilations, twenty identical native
output/count pairs and a successful ordinary native CLI/calibration capture.
Its aggregate remains failed because all eight deep-workload executions exceed
the existing guest-stack limit. The later ordinary offline replay passes with
committed validator dependencies at `2c26ea82eb2929c60eefbdb147f193541098ab9c`.

The earlier CI repair at `2c26ea8` removed redundant immutable Git reads from the summary
tests, retained their thirty-second deadline, and integrated main
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b` without reducing CPU.3c observation
requirements. The preceding PR CI run failed on a summary-test timeout and one
unattributed Wine startup failure; its canceled sanitizer job supplies no pass.
Those outcomes and the native research failure remain preserved below. Fresh
final-head native CI is required; no expensive research rerun was requested.


## Subsequent integration with BUILD.0c and CPU.3d

Main advanced to `dd66422f3fb050ca10e2fb58eab1f5e6348669dc` after the preceding
publication at `e6630280b45e3facab83b99061a39da76062c199`. This integration preserves
its ARCH.2 documentation, CPU.3d sequence tests and qualification requirements,
and BUILD.0c validation budgets and profiler cleanup. The final pre-publication
fetch also incorporated the eight documentation-only ARCH.4 updates in
`7fbe6166c1f8680f4a3e404ddbaa07da5f6475bf`, the resulting merge's main parent.
Compiler, CLI and runtime sources remain unchanged from the preceding PR head.

BUILD.0c's adopted `History.read_many` implementation supersedes the earlier
per-reader cache repair described below. It reads each invocation's complete
source snapshot in a bounded Git batch and returns an immutable mapping to that
invocation's consumer. It retains no source or revision cache across calls.
BUILD.1a's producer selection and shared lifetime validation use that same
snapshot, including every declared helper and the applicable compiler/CLI/driver
source scope. Historical hashes and applicability remain unchanged. The profiling
inventory includes all explicitly declared observation source maps so current
BUILD.1a source inputs receive the same before/after identity checks.

All 33 main-line historical observation contracts and all 21 form definitions
are retained. Thirteen explicit successor contracts bind the combined CMake
registration; only their ID and that build-source digest differ from main.
Eighteen form projections update their twenty observation-contract references.
Seven same-named, differently hashed branch contracts are preserved verbatim in
[the second branch-history record](followup-validation/pre-integration-observation-contracts-e663028.json),
with their original source revision, blob and hashes. The existing thirteen
required observation/sequence gate selections remain unchanged. The thirty-second
compilation watchdog and sixty-second sequence-test budget remain unchanged.
Fresh applicable evidence and maintainer review remain required for the explicit
source-scope reassessments; no instruction qualification is inferred from merging.

### Local integration checks

These checks exercised the merged working sources on Linux before publication.
They do not replace final-head macOS CI or relabel the retained native captures.

| Command or check | Result |
| --- | --- |
| `python -B tests/benchmarks/compilation/test_summary.py -v` | 239/239 passed in 8.351 seconds, including validation-budget, profiler ownership and BUILD.1a lifetime controls |
| `python -B docs/research/test_evidence_revisions.py` | 25/25 passed in 20.385 seconds |
| `python -B tests/benchmarks/compilation/test_historical_evidence.py` | 2/2 passed; retained historical interpretations unchanged |
| `python -B docs/research/compilation-backend-lifetimes/test_replay.py` | 28/28 passed |
| `python -B docs/research/compilation-backend-lifetimes/followup-validation/test_ir_replay.py` | 11/11 passed |
| `python -B docs/research/compilation-backend-lifetimes/followup-validation/test_native_capture.py` | 13/13 passed |
| `python -B tests/differential/qualification.py --structural-only --base-ref 7fbe6166c1f8680f4a3e404ddbaa07da5f6475bf` | Passed against final incoming main |
| `python -B tests/differential/test_qualification.py` | 76/76 passed |
| `python -B tests/differential/test_coverage.py` | 50/50 passed |
| `python -B tests/differential/test_sequence_observations.py` | 9/9 passed |
| `python -B tests/differential/test_qualification_evidence.py` | 64 passed; one skipped because the pinned Unicorn dependency is unavailable |
| `cmake --build build/tmp/lifetimes-release --target backend_lifetime input_lifetime --parallel 2` | Passed |
| `ctest --test-dir build/tmp/lifetimes-release --output-on-failure -R '^(input_lifetime\|backend_lifetime)$' -j 2` | 3/3 passed, including the fixture prerequisite |
| `make format-check` | Passed with pinned LLVM 23.1.5 |
| `make lint` | Blocked before analysis: dependencies for configured `build/lint` are missing; not a lint pass |

Independent review verified all qualification preservation claims, the combined
workflow and test registrations, every declared helper's source binding, and the
complete fourteen-path profiler source inventory. An offline replay of the
original native ordinary capture through the merged validators passed all 26
checks: two driver cells, twelve CLI calibration cells, eight lifetime sequences
and six disabled-profile cells. It executed no native binaries. The separate
historical archive wrapper retained its expected incomplete outcome because the
bounded capture has no `capture.json` envelope. All thirteen original evidence
artifacts retain their exact byte counts and SHA-256 identities.

## Revisions and retained source

| Role | Exact revision or identity |
| --- | --- |
| Reviewed BUILD.1a revision | `8efa3307867146addccae84a14b8872cbf441609` |
| Latest PR #80 head when this follow-up began | `1274cd8a4322d7414f7799fd6c533cfb5f4f716f` |
| Original paired baseline | `7cfd438fa77baa7feff14261b03a206b8738ffe5` |
| Original measured candidate | `22702b812bb3fee7601e657c45c53b39d4786cc5` |
| Published BUILD.1a implementation | `115051746dd08de4f651d7d1724171ae62a23fac` |
| Complete tree shared by measured and published implementations | `7bbc62270a88f4a4e79303768480ca7084d52e9d` |
| Original follow-up validator checkpoint | [`ff12dd362735be6103924b4bde3432d5317d94a3`](https://github.com/RecastIR/forge/commit/ff12dd362735be6103924b4bde3432d5317d94a3), tree `7fa73b883900a9e661f43d025d91a2ef4a00ca85` |
| CI repair and integrated validator checkpoint | [`2c26ea82eb2929c60eefbdb147f193541098ab9c`](https://github.com/RecastIR/forge/commit/2c26ea82eb2929c60eefbdb147f193541098ab9c), tree `00f244bcb0b20ff82a1e5285e1d3c78339472059` |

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
| Follow-up `ff12dd3`, [bounded native run 48141205585](https://github.com/RecastIR/forge/actions/runs/48141205585) | `qualify` 147743028911, workflow 445982212 | Completed, failed overall: forty successful native compilations; twenty identical output/count pairs; twenty-four of thirty-two finite executions passed |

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
binds the single launched run to source `ff12dd3` and baseline `7cfd438`. Its
[earlier queue observation](followup-validation/native-pending-ff12dd3.json)
remains unchanged as historical evidence from 14:42:18 EST on December 8, 2026.
The run subsequently acquired a runner and failed technically; the queued
snapshot is not its current outcome.

## Completed bounded native run — failed deep execution applicability

The [bounded native run 48141205585](https://github.com/RecastIR/forge/actions/runs/48141205585), job 147743028911, acquired a macOS 26 ARM64 runner and completed on December 8, 2026. Its producer remains exact source checkpoint `ff12dd362735be6103924b4bde3432d5317d94a3`; the run failed overall. Artifact 16209799965 is 2,736,804 bytes with SHA-256 `f7a2b8923e5c7bd7f99b336bf87c8f6c2954912aededdf0ca1c0bb80424f4287`. All 393 files covered by its complete workflow hash inventory match. The [original artifact](followup-validation/native-ff12dd3-attempt1.zip) and failed aggregate are retained without changes. The [independent inspection](followup-validation/native-ff12dd3-inspection.json) records its exact checks and limitations.

All **40 native compilations succeeded**. The **20 baseline/candidate pairs have identical complete compiler count vectors and identical retained Mach-O bytes**; every candidate compilation records its three completed owner releases. Both clean builds and all recorded post-capture source/build/product/tool checks completed. A later offline inspection independently reconstructs the complete pinned source scopes (181 baseline files and 184 candidate files), verifies their committed bytes and nine producer dependency hashes, and rehashes every retained input and output. It does not claim to rehash the absent compiler/tool binaries or to rerun native executables on Linux.

The runtime result remains **24 successful finite executions out of 32 attempts**, with eight dense cases excluded from execution as planned. All eight `deep-3000` executions failed identically across baseline/candidate, O0/O2 and repetitions: actual exit 125 versus the scalar oracle's 208, empty standard output, and exactly `forge: guest memory fault address=0x6fffffe8 access=2 reason=4` followed by a newline. The paired aggregate remains failed, with 16 of 20 successful pairs. These matching failures establish neither successful deep execution nor native guest qualification.

The failure follows from the existing guest-stack bound. `runtime/include/forge/process.h` defines a 4,096-byte stack at `0x70000000` and entry RSP at base plus 4,056. The selected generator emits 150 deep frames; every non-leaf frame reserves 40 bytes and CALL installs an eight-byte return slot. The 85th nested call therefore attempts the return-slot write at `base + 4056 - 85 * 48 = 0x6fffffe8`. `GuestMemory::reserveReturn` rejects that write through the checked stack boundary, and `runtime/src/startup.cpp` renders the stack fault and exits 125. The arithmetic oracle describes a result the current bounded stack cannot reach. No stack bound, reference expectation, captured outcome or gate was changed to turn this failure into a pass.

The ordinary current-producer native path did complete independently: two driver compilations and all twelve actual CLI profiling/sampling calibration cells passed, and the retained ordinary summary has zero measurement or calibration errors. Two driver and six profiled CLI records carry complete owner-release sequences; profiling-disabled cells carry none. The [clean ordinary replay](followup-validation/native-ordinary-replay-2c26ea8.json) at `2c26ea8` independently passes twenty-six checks through the current harness, shared lifetime/calibration validators and Git-history-bound summary. All fourteen validator dependencies match the committed bytes before and after replay; numerical groups and calibration reproduce exactly. Its [archive](followup-validation/native-ordinary-replay-2c26ea8.tar.xz) retains commands, fresh reports and the inspection script. Ordinary output binaries remain producer-declared hashes rather than independently retained bytes. The historical BUILD.0 archive wrapper correctly returns incomplete, exit 2, because this bounded capture lacks `capture.json`; no archive metadata was invented and that wrapper is not represented as passing.

The compilation observations are useful despite the execution failure. For `large-body-10000`, the two-repetition paired median parent RSS at backend entry decreased by **10.367 MiB at O0** and **10.430 MiB at O2**; the corresponding non-atomic multi-process backend sample peaks decreased by **10.289 MiB** and **10.383 MiB**. Other selected workload/optimization parent-RSS median differences ranged from −0.047 to +0.156 MiB. These are bounded observations from this run, with two alternating repetitions and substantial host load. They do not establish a general speedup, a memory bound, independent guest correctness, or allocator page return. The earlier Linux measurement and conclusion remain unchanged.
## CI failure repair and integration with current main

The [completed CI record](followup-validation/ci-0d6f44f-results.json) and
[selected raw diagnostic archive](followup-validation/ci-0d6f44f-diagnostics.tar.xz)
retain run [48145824031](https://github.com/RecastIR/forge/actions/runs/48145824031)
at PR head `0d6f44f`, tested merge `f24b8bcdb27796400d7516a9918527fb319934ac`.
The archive retains all Windows result records and streams, both failed-case
build executables and their build indexes, exact failure metadata, relevant job
logs and the presets analysis artifact. Other Windows fixture executables remain
in the original Actions artifact; the selected archive does not claim to include
them.

| Job | Actual result and implication |
| --- | --- |
| `quality-linux`, 147759385917 | Passed, including retained-evidence validation and formatting; Linux-owned lint was not selected |
| `windows-fixtures`, 147759386760 | 163/164 references passed. Release `runner/exit_and_stderr` failed before readiness with Wine launcher status 1; no guest outcome was observed. The diagnostic provides no underlying component cause. Same-case Debug and following Release captures passed |
| `macos-dev`, 147761280888 | 63/64 CTests passed; only `compilation_scalability_summary` timed out at 30.02 seconds. The log does not identify a stalled Python frame. Independent fixture comparison was not reached |
| `macos-presets`, 147760225414 | Release, Xcode Debug and Xcode Release CLI/fixture checks each passed 2/2; layout passed. Whole-unit and changed-line analysis each covered all 139 source units, including all 158 compile-command variants, with every exit 0 |
| `macos-sanitize`, 147761280513 | Canceled with no steps; the API supplies no cancellation cause or sanitizer result |
| `regression-gate`, 147801252071 | Failed because required fixture/native evidence was absent after the producer failures and cancellation; the gate behaved as required |

The presets report says `scope=owned` and `FORGE_FULL_MACOS_LINT=0`. Independent
comparison with the owner registry nevertheless establishes complete 139-unit
coverage: shared-input invalidation selected the full macOS inventory. This is
a full static-analysis pass at the tested merge, not at the later repair commit.
No fresh sanitizer or leak result is inferred from the canceled job.

At the historical `2c26ea8` repair, profiling the same 188 summary controls found
1,429 subprocess launches before the repair and 687 afterward. That implementation
reused successful exact commit IDs and immutable committed blob bytes within one
reader. Named refs still resolved
on each call; missing objects, ancestry and shallow-history state remain live.
Four new controls plus the extended shallow-fetch control verify those boundaries.
The full historical reader suite passes 25/25 after fetching the six exact RTP.2a
revisions. This removes 742 process launches, about 52%, without changing producer
applicability, assertions, the thirty-second CTest limit or the summary result.
The local unprofiled suite changed from 6.628 to 5.756 seconds; the integrated
CTest run passed at 5.96 seconds. These single Linux timings do not establish a
macOS pass. Main's verbose progress and twenty-five-second diagnostic traceback
remain enabled for the next hosted run.

Main advanced while the prior CI was queued. Integration preserves its complete
CPU.3c, NET.1 and I/O changes, including all fifteen form definitions and their
obligations. The two branches independently used the same ordinary v5 identifiers
for different contracts. Both original BUILD.1a records, exact hashes, transitions
and source revision are retained verbatim in
[the branch-history record](followup-validation/pre-integration-observation-contracts-0d6f44f.json).
All twenty main-line historical observation contracts remain unchanged. Seven
new successors—v6 for the original arithmetic cases and v3 for the five CPU.3c
observation cases—differ from main only in their ID and the combined
`tests/CMakeLists.txt` hash. Twelve form projections update fourteen contract
references; every other form field is identical to main. The existing seven
bounded-observation gate selections remain unchanged. Fresh ordinary evidence
and maintainer review are still required; the source reassessment does not
certify instruction semantics or alias the two different historical v5 records.

The [repair check record](followup-validation/ci-repair-2c26ea8-checks.json) and
[raw local-check archive](followup-validation/ci-repair-2c26ea8-checks.tar.xz)
retain the prepared-source commands and exact outcomes for the tree subsequently
committed as `2c26ea8`:

| Check | Result |
| --- | --- |
| Compilation consumer aggregate / history reader | 188/188 and 25/25 passed |
| Historical BUILD replay / paired controls / retained IR controls / native-capture controls | 2/2, 28/28, 11/11, 13/13 passed |
| Integrated Release CTest | 7/7 passed, including fixtures, ownership and evidence consumers |
| Instruction qualification / architectural observation / coverage controls | 74/74, 5/5, 48/48 passed |
| Qualification evidence controls | 63 passed; one real-reference integration control skipped because pinned Unicorn 2.1.4 is unavailable locally |
| Independent-reference controls | 124/124 passed |
| Structural qualification against integrated main | Passed with explicit nineteen review transitions |
| Whole-tree `make format-check` | Passed with pinned LLVM 23.1.5 |
| Local `make lint` | Blocked before analysis by missing configured dependencies; the earlier hosted analysis is recorded separately |
| Independent merge audit | All historical records, semantic fields, expectations and existing gate selections preserved |

No fixture expectation, guest-stack bound, test deadline or regression gate was
relaxed. No research rerun was launched. The next ordinary PR run must establish
whether the timeout repair succeeds on macOS and produce the missing current
sanitizer and independent-reference evidence.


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
failure. The subsequent `0d6f44f` Dev run passed the corrected native input test
within its 63/64 completed CTests; its separate summary timeout still failed the
aggregate.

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
configuration supports native ARM64, while this host is x86_64. The later `0d6f44f` presets job completed the full native
analysis inventory; final-head native analysis remains a distinct CI obligation. No sanitizer default or static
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

## Memory and Resource Safety of the integration

Each bounded bulk read returns immutable source bytes owned by its invocation's
consumer. The integrated reader retains no source/revision cache, subprocess or
file handle across calls. Named refs, newly fetched history and missing objects
remain live observations. The earlier cached-reader measurements remain
historical results at their recorded checkpoint. Compiler ownership, source
protection, atomic publication, guest-stack bounds and native cleanup are
unchanged. No new native sanitizer or LeakSanitizer pass is inferred from this
merge or from the queued CI jobs.
