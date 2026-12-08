# IO.1b experimental qualification

This directory contains isolated native reference specimens and an independent
operation-lifecycle model for the [architecture report](../guest-io-execution-architecture.md).
No fixture links Forge or admits a new production API.

## IO.1b.1 follow-up

The four review findings are addressed in the [validation and disposition record](validation.md).
The production audit remains `2f27727a35f56a1d9977e38c3af7a4a58bffe594`.
The follow-up starts at `157c745e3676e139b99261bb7104b8304ce0cf02`; integration of
MEM.2a.3 main at `b2a44e51a89b0093dcbe1584e7ca401eb0993846` is separate from that audit.

The [minimum synchronous memory contract](../guest-io-execution-architecture.md#54-minimum-synchronous-deferred-memory-contract)
now requires verified whole-call stability or identity-bound MEM access for every
deferred data, count, status and metadata operand. Numeric-address validation,
RUNNING state and retained storage do not establish the original binding.
The separately pinned [FS.1 reconciliation](../guest-io-execution-architecture.md#fs1-synchronous-handoff-reconciliation)
records remaining IO.2a choices and first-consumer gates.

[Historical producer contracts](historical-contracts.md) bind the audited driver,
command inventory, exact timeouts, compiler/host probes, environment overrides
and instrumentation scope. The original Windows semantic failure now undergoes
all reached-stage checks and rejection by its exact audited original predicate;
it remains failed and cannot satisfy successful-profile requirements. Unknown
failure contracts are explicitly rejected for review.

The model's `bounded-lifecycle-traces-v2` contract adds actual, identity-bound
events for all 20 IO-M21 schedules. Historical `bounded-lifecycle-v1` receipts
retain their summary-only scope. See [the model contract](lifecycle-model.md)
for the 33 model semantic corruption controls and selected `T < P < D` policy.

The current ledger retains **12 receipts: eleven passed captures and one valid
record of a failed experiment**. All eight original receipts and ledger entries
remain unchanged. The four new captures are two normal/sanitizer pairs: an
initial successful trace producer, and the final formatter-corrected producer.
Both pairs are preserved; current applicability is supplied by the final pair.

| New evidence | Exact producer | Historical result / current source scope |
| --- | --- | --- |
| Initial v2 [release](evidence/model-traces-v2-initial-release.json) / [sanitize](evidence/model-traces-v2-initial-sanitize.json) | `2c4bdda56f08627b77ef40ca98346abdb5b84e4b` | Passed; lifecycle.cpp source changed only by subsequent formatter output |
| Final v2 [release](evidence/model-traces-v2-release.json) / [sanitize](evidence/model-traces-v2-sanitize.json) | `ced36e5e2c058d83439199dcc8b3ac57db0a4698` | Passed; final model producer scope unchanged |

The final pair ran on Linux x86_64 with GCC 13.3.0. Each contains all 21 scenario
families and 20 actual schedule traces and rejects all 33 model controls.
The [capture recipe](model-ci.yml) and [validation recipe](validation-ci.yml)
are retained under this research directory. The temporary active workflow is
removed from the final research diff. Native Windows and Darwin recapture was
unnecessary because their producer scopes and fixtures are unchanged.

Full historical checking rejects **566 corruption-control instances** and
accepts **35 positive variations** across the twelve receipts. These include
43 controls against the failed Windows record. Counts include repeated controls
across profiles, not new native experiments. Exact per-control rejection layers
and reasons are in [the retained validation output](validation/historical.json).
The [source applicability report](validation/applicability.json) keeps historical
v1, initial v2 and current v2 applicability separate. The
[preservation report](validation/preservation.json) verifies all original bytes,
36 audit identities and fresh restoration of the archived local producer.

## Capture and validation boundary

The audited baseline is `2f27727a35f56a1d9977e38c3af7a4a58bffe594`.
Commit each producer before capture. `capture.py` requires an exact requested
revision and records the source scope, SHA-256 identities, host/SDK/compiler,
commands, binary identity, raw stdout/stderr and normalized observations. It
retains a failed receipt when compilation, execution or semantic validation
fails. Output directories must be fresh. `--allow-dirty` is development-only
and cannot enter historical qualification.

`validate.py` verifies immutable receipt hashes and committed producer files,
then validates reached-stage producer contracts, scenario-specific fields,
exact JSON types and semantic relationships. Current predicates are explicitly bound to audited historical
fixture/predicate hashes in `semantic-profiles.json`. Raw/normalized equality
alone is insufficient. Corruption controls rewrite both observations and raw
output and recompute their digest; valid nondeterministic characterizations
must still pass.

Native Windows x64 and Darwin ARM64 are separate profiles. Linux x86_64 runs
only the independent model. ASan/UBSan, where selected, instrument only the
standalone fixture translation unit and its exercised paths. The fixed sanitizer
environment disables leak detection, requires a nonzero failure exit, and
records that neither race detection nor global leak detection is claimed.
System libraries, kernels and Forge are not instrumented. Native/API fixture
success is not evidence of production Forge correctness.

The capture ledger is append-only during this investigation. Historical failed
receipts stay failed; later fixes receive new producer commits and captures.
Hosted entries bind run/attempt/job/artifact metadata, producer head, workflow
event revision and workflow bytes. Offline consistency does not independently
authenticate execution or recover expired artifacts.

Receipt files preserve exact producer bytes. Windows captures contain CRLF;
the directory's scoped Git attributes prevent receipt newline conversion and
treat CRLF as a line ending while retaining ordinary space/tab checks. They are
not normalized to make a historical digest or a whitespace check pass.

## Reproduction

From the repository root, after committing the producer:

```sh
git fetch docs/research/guest-io-qualification/evidence/local-producer.bundle \
  refs/heads/research/io1b-local-producer
IO1B_REVISION=$(git rev-parse HEAD)
python3 -B docs/research/guest-io-qualification/capture.py --kind model \
  --expected-revision "$IO1B_REVISION" --output build/tmp/io1b-model-release
python3 -B docs/research/guest-io-qualification/capture.py --kind model --profile sanitize \
  --expected-revision "$IO1B_REVISION" --output build/tmp/io1b-model-sanitize
python3 -B docs/research/guest-io-qualification/validate.py historical \
  --require-profiles --require-model-traces --self-check
python3 -B docs/research/guest-io-qualification/validate.py applicability \
  --revision HEAD --require-profiles --require-model-traces
python3 -B docs/research/guest-io-qualification/preserve_history.py \
  --output build/tmp/io1b-preservation.json
```

The capture commands create new observations; they do not register or replace
ledger evidence automatically. A new compiler/host/producer contract needs the
explicit audit described in [historical-contracts.md](historical-contracts.md).
Use `--require-model-traces` for current strengthened qualification; omit it
when intentionally replaying only a historical v1 ledger.

The initial fetch restores the archived local producer object for historical
validation; it updates `FETCH_HEAD` and does not move the current branch. The
bundle requires the audited baseline in local history. Preserve full history or
use `--history` with a complete repository; current files are never substituted
for a missing producer.

For native Windows, select MSVC `14.44.35207` and Windows SDK `10.0.26100.0` on
an x64 Windows host and use `--kind windows`. For native Darwin ARM64, select
the native compiler with `--compiler "$(xcrun -f clang++)"` and use `--kind darwin`
for release and sanitizer captures. The exact hosted recipes are
[Windows](windows-ci.yml) and [Darwin](darwin-ci-steps.yml). The latter temporarily
reuses the ordinary macos-dev allocation; no fourth macOS allocation or permanent
workflow is introduced.

## Qualification inventory

| Profile | Scenario scope | Authority |
| --- | --- | --- |
| Windows named pipes/events/IOCP | IO-O01–IO-O09, including five IOCP mode cases | [Fixture](windows.c), [semantic predicates](windows_semantics.py), [contract limits](windows-contracts.md) |
| Darwin pipe/kqueue/dispatch | IO-H01–IO-H06 | [Fixture](darwin.cpp), [semantic predicates](darwin_semantics.py), [mechanism limits](darwin-mechanisms.md) |
| Independent lifecycle | IO-M01–IO-M21, including bounded interleaving enumeration and defined negative controls | [Fixture](lifecycle.cpp), [semantic predicates](model_semantics.py), [scenario obligations](lifecycle-model.md) |

## Retained qualification and research correction

The [capture ledger](captures.json) names immutable receipts and their source
revisions. [Upstream and producer identities](upstream-sources.md) explain the
relationship between the audited baseline, native producer, workflow event and
final report. All native scenarios are isolated specimens; no new API is
executed through Forge.

| Profile | Producer | Scenarios | Retained result |
| --- | --- | --- | --- |
| Windows x64 native release | `a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6` | IO-O01–IO-O09; five IOCP cases inside O08 | [Passed](evidence/windows-release.json) |
| Darwin ARM64 native release | `cd499a625a7c893a57c5d2d51e3e5991765d8aba` | IO-H01–IO-H06 | [Passed](evidence/darwin-release.json) |
| Darwin ARM64 native ASan/UBSan | same `cd499a625...` producer | IO-H01–IO-H06 | [Passed](evidence/darwin-sanitize.json) |
| Linux x86_64 model release | same `cd499a625...` producer | IO-M01–IO-M21; 20 enumerated schedules in M21 | [Passed](evidence/model-release.json) |
| Linux x86_64 model ASan/UBSan | same `cd499a625...` producer | IO-M01–IO-M21 | [Passed](evidence/model-sanitize.json) |
| Initial Windows closure hypothesis | same `cd499a625...` producer | Nine native rows; O06 expectation mismatch | [Preserved failure](evidence/windows-closure-predicate-failed.json) |
| Earlier local model release / ASan/UBSan | `24d45a344e4a854b9370bf47aac42720afa3ce8e` | IO-M01–IO-M21 in each capture | [Release](evidence/model-local-release.json) / [sanitize](evidence/model-local-sanitize.json), preserved unchanged |

At the original reviewed revision `157c745e...`,
`historical --require-profiles --self-check` validated all five required passing
profiles across seven passing captures and preserved the failed capture's status.
That historical baseline rejected **184 control instances** (39 Windows, 25/26 Darwin, and 23/24 model
at each of two producer revisions), including coordinated semantic corruptions.
It accepted seven
legitimate characterization instances (three Windows and two per Darwin
profile). These are repeated validator checks across profiles, not 184 distinct
native experiments. [Baseline results](validation/baseline-historical.json) and
[baseline source applicability](validation/baseline-applicability.json) were
reproduced before the follow-up. Current expanded results and explicit v2
requirements are reported above.

The earlier local model receipts were produced before the GitHub-published
producer. Their local commit has the same tree as `cd499a625...` but a different
commit identity. They remain separate observations with their original hashes;
neither their revision nor their status is rewritten. The
[Git bundle](evidence/local-producer.bundle) preserves that exact commit and its
required objects, with SHA-256
`61dea2dbc4072ba5bb7908cf443f3e10eb31e5979b4a2f41fe6cce44e81145f4`.
The ordinary published producer/event commits remain in the PR ancestry.
The [archive object inventory](evidence/local-producer-inventory.json) records
the inspected 35 objects, including delta bases: every object is already in the
published research tree or audited public baseline except the exact local commit
metadata. Restoration was checked in a fresh history repository where that
producer was initially absent. Importing the bundle restored the original commit,
its tree matched the published producer, and validation of all eight retained
receipts passed with the same semantic/control results.

The first published producer,
`cd499a625a7c893a57c5d2d51e3e5991765d8aba`, produced the Linux model release
and ASan/UBSan receipts. Both contain all 21 scenarios, including 20 individually
checked outcome summaries in IO-M21; these historical receipts contain no
actual per-schedule transitions. The original 17 model-specific corruption
controls rejected coordinated semantic changes; the common driver adds provenance/instrumentation
controls. The sanitizer environment disables leak detection. These results
challenge the proposed protocol on Linux x86_64 and are not native Windows or
Darwin qualification.

The same producer's native Darwin release and sanitizer profiles passed all six
IO-H scenarios on macOS 26.7.2 (25G332), Darwin 25.6.0, ARM64 with 16 KiB pages,
Xcode 26.6 / SDK 26.5 and Apple clang 21.0.0 (`clang-2100.1.1.101`). Both used
Python 3.12.10. The native observations establish the following bounded results:

| Scenario | Observed result | Limitation |
| --- | --- | --- |
| IO-H01 | Empty nonblocking read returned EAGAIN; controlled blocking-mode reader received `A` | Worker-entry gate does not prove prior kernel sleep |
| IO-H02 | kqueue reported one ready byte; after another read drained it, the late read returned EAGAIN with destination unchanged | Readiness is not a transfer or byte reservation |
| IO-H03 | Worker-held duplicate read `C` after the original descriptor closed | Deferred execution ownership; not a syscall already blocked in the kernel |
| IO-H04 | Cancellation requested during a gated dispatch handler; cleanup remained zero until handler release, then closed exactly once | Source cancellation does not interrupt the active handler |
| IO-H05 | Forced descriptor-number reuse read new `F`; retained duplicate read original `E` | Defined identity reassociation, not undefined concurrent close |
| IO-H06 | Short read preserved `GHI`, then EOF; separate committed `J` preceded a later EPIPE write | No claim that one syscall returned both a positive count and an error |

Each Darwin profile rejects 17 fixture-specific semantic corruptions and accepts
two legitimate descriptor/diagnostic variations. The common validator adds host,
command, source and instrumentation controls. The supporting
[CI host record](evidence/darwin-ci-host.json) has SHA-256
`1e37e2468f7b63ad434dd476a291f40d9de2c04e17779896d57a12c9369c06f2`;
the semantic validator obtains its actual OS/SDK/compiler facts from the primary
capture receipts, not from that ancillary CI record.

### Closure is not explicit cancellation

The first Windows capture at that producer compiled and executed all nine
scenarios, then **failed semantic validation** in IO-O06. The original predicate
assumed `ERROR_OPERATION_ABORTED` (995) after last-server-handle closure. Native
Windows instead reported `ERROR_BROKEN_PIPE` (109), a failed matching IOCP packet
with key 4660, and a signaled terminal event. Explicit `CancelIoEx` in IO-O04
reported 995. This is a useful distinction between resource closure and an
explicit cancel request, not a reason to accept arbitrary errors.

The original [failed receipt](evidence/windows-closure-predicate-failed.json)
remains byte-for-byte unchanged with `status: failed`. The corrected predicate
requires exactly 109 for this named pipe/OS profile and adds a control that
rejects substitution of 995. The fixture source is unchanged. Evaluating the new
predicate against the old raw rows was diagnostic only. A fresh native capture
at `a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6` then passed all nine scenarios
with the corrected predicate. Pinned Wine named-pipe source
corroborates this mechanism without replacing the native reference. See
[the correction record](windows-contracts.md#correction-of-the-initial-closure-hypothesis).

Both Windows captures used Windows Server 2022 Datacenter 20348.5870, AMD64,
SDK 10.0.26100.0, MSVC toolset 14.44.35207 (compiler 19.44.35230) and Python
3.12.10. The passing profile observed actual immediate completion and
`ERROR_IO_PENDING` paths, successful pending transfer, explicit and racing
cancellation, shared manual/auto-reset event behavior, immediate-success IOCP
suppression versus pending delivery, low-event-bit suppression, and access-denied
submission without a packet in the bounded probe. The captured race took the
canceled outcome; the validator's other accepted race outcomes are synthetic
characterization controls, not falsely reported native winners.

The passing Windows and Darwin artifact ZIP hashes were independently matched to
hosted artifact metadata before extracting the retained receipt bytes. Hosted IDs,
digests and event/workflow hashes are in the ledger; the original failed Windows
receipt is never reclassified by the later correction.

### Repository checks and reproduction boundary

The original IO.1b local verification used Linux x86_64, GCC 14.2.0, CMake 3.31.6 and standalone
clang-format 23.1.5. The following runtime-only configuration passed all four
CTests (`runtime_contract`, `runtime_process_admission`, `runtime_sleep_adapter`,
`runtime_c_smoke`):

```sh
cmake -S . -B build/tmp/io1b-runtime -DFORGE_RUNTIME_ONLY=ON \
  -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Debug
cmake --build build/tmp/io1b-runtime -j3
ctest --test-dir build/tmp/io1b-runtime --output-on-failure
```

All three isolated C/C++ fixtures passed clang-format 23.1.5 `--dry-run --Werror`.
The runtime-only quality entry point
`cmake -DFORGE_RUNTIME_ONLY=ON -DACTION=format-check -P cmake/quality.cmake`
passed. Python syntax inspection, `git diff --check`, and all 36 pinned
source-audit file/blob identities passed local checks.

During the original IO.1b investigation, ordinary local `make format-check` and `make lint` were attempted
and could not run in this x86_64 container: the former requires a complete LLVM
23 installation and the latter requires the provisioned lint preset. Their
failures are environment limitations, not claimed successes. Final hosted CI
must supply the normal full formatter/lint/build/test and `regression-gate`
results. Linux-host quality can legitimately delegate static analysis to the
macOS quality job; a green skipped Linux lint step is not a lint result.

The active Darwin capture block is removed after retaining observations; its
versioned recipe remains. The temporary Windows workflow is removed after the
corrected capture. Final CI and publication status are recorded on the focused
research [PR #64](https://github.com/RecastIR/forge/pull/64) against `main`, which
remains unmerged. Its publication record identifies the exact final head and
matching CI run; the earlier native capture runs are not substituted for that
final gate. No permanent root build configuration or extra macOS allocation is
introduced.

IO.1b.1 used hosted execution because its attached workspace executor was
unavailable. The exact committed model producers, archive restoration, runtime-only
build/tests, syntax/whitespace checks and pinned fixture formatting are recorded
in [validation.md](validation.md). Final ordinary Forge CI and regression-gate
status belongs to the exact final PR head, not a superseded capture run.
