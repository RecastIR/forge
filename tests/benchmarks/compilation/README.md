# Compilation scalability harness

This is the opt-in compilation research harness for retained BUILD.0 evidence
and the reviewed BUILD.1a producer. The canonical
[investigation and methodology](../../../docs/research/compilation-scalability.md)
describe the historical scalability measurements and their limits. The
[backend lifetime investigation](../../../docs/research/compilation-backend-lifetimes.md)
records the later ownership change and its qualification scope. No scale matrix
runs in ordinary PR validation.

## Components

- `driver.cpp`: calls the production PE-entry analysis, recovery, LLVM emission
  and publication interfaces; selects existing O0/O2 native output behavior.
- `workloads.py`: deterministic SDK-free Windows x64 procedure/graph generator
  and independent PE retention inventory.
- `measure.py`: isolated-process-group wall/CPU/RSS/disk observations with
  timeout cleanup; scan sums are estimates, never sums of separate peaks.
- `run.py`: fresh committed-revision experiments, actual-count verification,
  exact identity/provenance records, outcome classification and raw receipts.
- `summarize.py`: independently validates retained evidence and calculates
  descriptive statistics and explicitly hypothetical resource scenarios.
- `verify.py`: binds retained hosted captures to historical Git sources and
  optionally compares source applicability at another committed revision.
- `contracts.py`, `validate_observations.py`, `inventory.py`: select reviewed
  historical or current producer semantics, reconstruct raw compiler observations and
  reconcile the configured experiment inventory independently of producer
  qualification. Historical hosted verification additionally binds the full
  requested matrix and reconciles observed outcomes with the execution ledger.
  See [BUILD.0a / BUILD.0b contracts and limits](../../../docs/research/compilation-scalability/evidence-validation.md).
- `validate_lifetimes.py`: the shared interpretation of applicable owner-release
  records, used by ordinary measurements, calibration and BUILD.1a retained
  evidence replay. Producer applicability remains the caller's responsibility.
- `calibrate.py`: native 2×2 profile-on/off and sampler-on/off overhead experiment.
- `validate_calibration.py`: independently checks the retained calibration
  inventory, process/profile/diagnostic observations and derived ratios.
- `components.py`: explicitly provisioned pinned musl body probes. These are
  custom-entry upstream components, not qualified complete applications.

## Producer and observation contracts

The wire profile remains `forge.compilation-profile.v1`, with unchanged counter
and stage fields. BUILD.1a adds a separate `forge.compilation-lifetimes.v1`
record before the final ordinary profile. It does not add lifetime fields to
that profile or change its resource sample attribution and amplification
calculations. Driver diagnostics retain `forge.compilation-diagnostic.v1`;
calibration continues to parse the CLI's diagnostic format separately.

[The contract resolver](contracts.py) selects an internal `profile_contract`:

| Producer | Interpretation |
| --- | --- |
| Recorded BUILD.0 revisions | `forge.compilation-observations.build0`: original profile/diagnostic records and historical requirements; an unexpected lifetime record fails validation. |
| Reviewed BUILD.1a sources and measurement helpers | `forge.compilation-observations.build1a`: original observations plus the applicable lifetime record. |
| Unknown source or measurement-helper behavior | Unqualified until a reviewed contract is established. |

Historical source and producer hashes remain immutable. The four retained
BUILD.0 captures keep their original observer and workflow contracts. The known
paired baseline has its own source binding and the same pre-lifetime profile
semantics; an arbitrary future revision cannot select that historical behavior
by copying old helper hashes.

Current manifests record `source_sha256` for the reviewed compiler, CLI and
research-driver observation sources, alongside their Python producer identities.
The resolver checks those declarations against the explicit BUILD.1a
fingerprints. Source verification with Git additionally reads the exact recorded
commit; current working-tree bytes cannot replace historical source. A
documentation or validation revision can reuse the current contract only while
the relevant compiler and measurement-helper identities match.
Recorded digests select semantics but do not authenticate a capture by
themselves. Hosted provenance, build and binary identity, and source
applicability remain separate evidence obligations.

The raw parser rejects unknown `forge.compilation-*` schemas, duplicate lifetime
records and compilation records following the completed profile. Historical raw streams are
never rewritten to add lifetime observations. The measured BUILD.1a candidate
revision also remains distinct from its published implementation commit, even
where their complete trees agree; use the retained bundle and restoration
procedure in the [lifetime investigation](../../../docs/research/compilation-backend-lifetimes.md).

### Lifetime applicability and limits

| Execution path | Required interpretation |
| --- | --- |
| Successful owning CLI IR or research-driver IR | `analyzed_image`, `llvm_module`, then `llvm_context`; IR serialization is the completion boundary and no backend interval is required. |
| Successful owning O0 object or native compilation | All three releases precede code generation; no optimization interval is permitted. Native linking and publication remain required for executable output. |
| Successful owning O2 object or native compilation | All three releases precede the first external backend interval; applicable optimization, code generation, linking and publication intervals remain required. |
| Borrowed module publication API | No claim that the publication API destroyed caller-owned resources. |
| Profiling disabled | No ordinary profile or lifetime record; normal CLI diagnostics are unaffected. |
| Frontend or serialization failure | No record or an applicable release prefix may be retained. Uninstrumented failure unwinding is a stated limitation, not evidence that objects remained alive. |
| Backend failure | A retained profile showing backend entry requires all three preceding release observations, with `success=false`. Completed owner destruction does not turn the failed compilation into a successful one. |
| Interrupted execution | A complete stream may be absent. The validator does not infer a completed release sequence from missing records. |

For completed owning paths, [the shared validator](validate_lifetimes.py) checks
the exact record fields and types, measured PID, compiler outcome, unique owners,
destruction order and timestamps. Analyzed-image release follows completed LLVM
construction and verification and precedes serialization. Module release follows
successful serialization; context release follows module release. Both LLVM
owners precede the first applicable backend interval. IR-only and O0 paths use
their actual stage inventories.

Current RSS and process-lifetime high-water observations are nullable,
nonnegative integers. High-water observations remain cumulative across stages
and releases; they are not stage-local peaks. A completed destruction event does
not establish allocator page return or require a reduction in RSS. Summaries
expose validated lifetime observations separately from existing numeric metrics.

The supplemental historical IR comparison retained subprocess commands and exit
statuses but no independent observer PID, process interval, CPU or wait4 record.
Its replay explicitly opts into `allow_unmeasured=True`, checks the compiler's
internal intervals and profile/lifetime PID agreement, and retains those missing
measurement limitations. Ordinary benchmark and calibration consumers do not
enable this exception or manufacture missing observer fields from the profile.

## Lightweight checks

The summary's existing 30-second watchdog and serial CTest scheduling remain
required. Synthetic Git inputs are constructed once per test class and copied
as private object/ref/worktree bytes before each test. Evidence records and
validation invocations remain fresh. The existing `profile_validation.py`
records full inventories and passive test/fixture timing without changing
execution order or outcomes. See the [BUILD.0d investigation](../../../docs/research/compilation-validation/build0d/README.md)
for before/after evidence, ownership controls and native acceptance status.

```sh
python3 -B -m unittest discover -s tests/benchmarks/compilation -p 'test_*.py'
```

`test_harness.py` and `test_summary.py` run in ordinary CTest without live
process-table access. The summary entry also loads the inventory, raw-observation,
calibration, historical-contract and `test_profile_compatibility.py` negative
controls. The compatibility checks cover producer selection, missing or malformed
lifetime records, ownership order, failures, borrowed publication, profile-off
execution and IR/O0 stage applicability. These include deterministic Darwin
`ps` parsing and denied observation checks. `test_observer.py` retains the live process-group accounting
and timeout-cleanup checks; run it on Linux or Darwin with process observation
available. Native CI requires this standalone observer check before the existing
network-sandboxed compiler/test command, and the research workflow requires it
explicitly. This follows the existing native CTest qualification observer's
placement. A denied observation fails the live check; it is not skipped or
replaced by empty measurements. The compiler/test sandbox policy is unchanged.

`test_historical_evidence.py` separately requires a full-history checkout. It
verifies all four retained capture categories and expects the two historical
observer failures to remain failures. It also rejects a consistently reduced,
rehashed capture that contradicts the historical hosted request. The existing
Linux quality job explicitly fetches the four pinned measurement revisions
(which are outside the squash-merged `main` ancestry) and runs this mandatory,
lightweight step; no scale experiment is launched. Full unittest
discovery above includes this historical test and the live observer tests.

Historical summaries and hermetic source-integrity tests use the hash-checked
[BUILD.0 source snapshot](fixtures/README.md) for the original diagnostic
vocabulary and synthetic history. They do not read today's compiler as a
substitute for a retained producer. Full historical verification still checks
the actual committed sources. HOST.1's compiler changes require a new reviewed
compiler observation contract before new captures can qualify; they do not
rewrite the original BUILD.0 source identities.

An accepted timeout or memory-budget group kill is followed by a bounded drain
check: the root can be reaped while children are still exiting. Cleanup scans
and their duration are recorded separately from compilation RSS/CPU samples.
Only observing no nonterminal group members confirms completion. A two-second
deadline is checked between scans (Darwin `ps` has its own five-second timeout);
failure to drain, denied observation and real signal errors fail validation.
Unexpected live children after an ordinary root exit remain errors. Zero RSS
and a permission error are never substituted for observed disappearance.

The C++ `lift_command` contract test checks opt-in profiling, unchanged emitted
IR, measured counts and preservation of existing diagnostics/output on failure.
The research driver is `EXCLUDE_FROM_ALL` and built only by explicit request.

## Validation execution budgets

The summary CTest's 30-second deadline is an infrastructure watchdog. It does
not establish compilation speed, memory use, or scalability. All existing
semantic and negative controls remain required. The launch-heavy summary runs
alone within each CTest invocation so concurrent native builds and sanitizer
tests cannot consume its execution window. Each BUILD Git operation has
a five-second deadline; expired source reads produce explicit incomplete
history, never a successful verification. Historical source binding resolves
one commit and reads its distinct source blobs in one batch. Every validation
invocation reads fresh evidence; no successful result or parsed evidence is
cached across calls.

The [BUILD.0c investigation](../../../docs/research/compilation-validation-reliability.md)
records the before/after measurements, source ownership, required coverage,
hosted qualification and future evidence-growth limits. To measure this
validator locally without compiling workloads:

```sh
python3 -B tests/benchmarks/compilation/profile_validation.py \
  --repository . --suite summary --repetitions 3 --timeout 30 \
  --condition 'idle requested; warmed evidence inputs; OS caches uncontrolled' \
  --output build/tmp/validation-summary-profile
```

Use a fresh output directory. The tool retains every attempt, raw logs,
source/input identities, wall/CPU/RSS observations, subprocess counts and
validation counts. `--suite historical` measures the full-history replay;
`--cprofile` adds a separately interpreted function profile. Input inventory
hashing warms evidence caches before execution. A condition label does not
flush caches or establish an idle machine. No profiling result substitutes
for ordinary CI or changes the historical compilation experiment budgets.

The v2 report separates execution, measured outcome and cleanup qualification.
One root attempt owns the process group; nested workers inherit it and record
delegated cleanup. Only confirmed root retirement can qualify a passing
measurement. Python process creation and lifecycle operations use the guarded
main-thread contract described in the investigation; external commands must
remain in that group and retire their own descendants. Cleanup is bounded and
does not invoke a process-listing program. After observing worker exit, Darwin
queries at most two members of its still-owned group using system `libproc`.
Only an exact sole-leader result omits the otherwise-required group signal;
the direct child must still be reaped and group absence observed. A full buffer,
different member or unavailable query retains enforced group cleanup. Earlier v1 reports retain their original
outcomes and do not establish the new cleanup requirement.

## Native experiment

Follow the [build prerequisites](../../../docs/building.md), then:

```sh
make provision PRESET=release
make configure PRESET=release BUILD_TESTING=ON
cmake --build build/release --target compilation_scalability_driver forge lift_command --parallel 3
python3 -B tests/benchmarks/compilation/run.py --help
```

From the repository root, for example:

```sh
python3 -B tests/benchmarks/compilation/run.py \
  --driver build/release/tests/compilation_scalability_driver \
  --llvm-bin "$($LLVM_CONFIG --bindir)" \
  --startup build/release/libforge_startup.a \
  --runtime build/release/libforge_runtime.a \
  --out build/tmp/compilation-scalability-local \
  --sizes 1000,3000,10000,100000,1000000 --repetitions 3
for target in 1000 10000; do
  python3 -B tests/benchmarks/compilation/calibrate.py \
    --forge build/release/forge \
    --input "build/tmp/compilation-scalability-local/inputs/large-body-$target/input.exe" \
    --out "build/tmp/compilation-scalability-local/calibration-$target" \
    --repetitions 3
done
python3 -B tests/benchmarks/compilation/summarize.py \
  --experiment build/tmp/compilation-scalability-local \
  --output build/tmp/compilation-scalability-local-summary.json
```

`--families` selects comma-separated families. `--functions`, `--body`,
`--fanout` and `--data-bytes` are explicit independent generator controls;
zero chooses the documented family default. These controls are recorded with
each input. `--mode ir` emits only unoptimized process-entry IR, `object`
includes the backend, and `native` includes the final link and publication.
Only actual native Darwin ARM64 runs qualify the full target path.

A small current compatibility experiment can select `--mode object` or
`--mode ir`, one family, one size and one repetition instead of the scalability
matrix. Object mode schedules O0 and O2; IR mode schedules O0 only. Run
`summarize.py` against the retained ordinary manifest, receipts and streams to
exercise current producer resolution and raw observation validation. Such a
portable check establishes only the exercised object/IR and consumer paths; it
does not qualify native linking, executable behavior or native calibration.

Each child has `--timeout` and a sampled `--memory-limit-mib` guard. The
`--total-seconds` setting is a cutoff for starting new work, not a strict
wall-clock deadline: an in-flight generator or compiler may finish afterward.
The workflow has a separate hard job timeout. Compilation products are removed
after their hashes and sizes are recorded; generated inputs, source, raw logs,
profiles and scans remain. Tools are directed to a measured `TMPDIR`; files
they create elsewhere are outside the disk accounting scope.

## Existing open-source inputs

`--inputs FILE` accepts a JSON list with `id`, local `path`, `sha256`,
`license` and `source_revision`. Additional provenance is retained. Safe unique
IDs are required. Files are copied into the experiment before verification and
compilation. Optional `expected_reachable_functions`,
`expected_reachable_instructions`, `expected_call_edges` and
`catalogue_functions` become assertions, not replacement measurements.

The native workflow explicitly checks out the previously audited musl revision
and invokes `components.py`; builds/tests perform no implicit download. Source
and license digests come from the existing RTP provenance. The generated
`inputs.json` supplies two source-optimization variants to `run.py`. LLVM's
optimization of the lifted IR is separately labelled O0/O2 in the results.

## Calibration and limits

```sh
python3 -B tests/benchmarks/compilation/calibrate.py \
  --forge build/release/forge \
  --input build/tmp/compilation-scalability-local/inputs/large-body-1000/input.exe \
  --out build/tmp/compilation-scalability-calibration --repetitions 3
```

The calibration reports observed ratios without subtracting estimated overhead
from benchmark times. Three repetitions do not establish precise small timing
effects. Different exit-detection polling and non-atomic RSS scans remain
explicit limitations. A successful compile is not a guest runtime test; none
of these scripts executes the translated synthetic application.

Actual calibration requires macOS ARM64 and the built CLI. It covers all four
profile-on/off and sampler-on/off combinations. Profile-enabled BUILD.1a cells
must have their applicable lifetime observations; profile-disabled cells must
have neither profile nor lifetime records. The raw consumer validates both
sampled and unsampled cells under their distinct accounting contracts.
The native experiment example retains its two required reports under
`calibration-1000` and `calibration-10000` before summary generation. A standalone
calibration can instead use a fresh output directory as shown above.

The current native experiment retains its reviewed calibration obligation when
the native matrix and native host apply. Portable object/IR experiments do not
inherit that obligation merely because they generated an input at a calibration
target size. An unexpected calibration report without an applicable contract
still fails validation. Historical native calibration requirements remain
unchanged. Offline parsing and copied-record regression tests do not establish
that a new native calibration or implementation qualification ran.

## Retained hosted evidence

The committed native capture can be extracted and checked without LLVM or a
Darwin host. From the repository root, using a fresh extraction directory:

```sh
python3 -m zipfile -e \
  docs/research/compilation-scalability/native-2eeb9eb-evidence.zip \
  build/tmp/compilation-scalability-evidence
python3 -B tests/benchmarks/compilation/verify.py \
  --directory build/tmp/compilation-scalability-evidence --history . --target HEAD \
  --output build/tmp/compilation-capture-verification.json
python3 -B tests/benchmarks/compilation/summarize.py \
  --experiment build/tmp/compilation-scalability-evidence \
  --output build/tmp/compilation-capture-summary.json
```

This follows the shared [historical evidence conventions](../../../docs/research/evidence-revisions.md).
The capture record binds the hosted run/head, artifact identity, producer
digests and retained files. The historical workflow and producer contracts own
the requested matrix; the execution ledger independently owns the recorded
outcomes and canonical model selection. A standalone local experiment can use
a different matrix without claiming this hosted contract.
Original per-run receipts and logs remain beside
the aggregate results. Input and output binaries can be omitted from the
retained text evidence; their absence is reported and their bytes are not
claimed to have been verified by an offline check.

Historical integrity exits 0 for consistent records, 1 for contradictions and
2 for missing evidence/history. Source applicability compares the recorded
implementation and build scope with the requested committed target; it does
not rerun or requalify the compiler. A passing integrity check can describe
an unsupported workload with zero successful native cells. Keep verification
and recalculated summary outputs outside the immutable capture directory.
