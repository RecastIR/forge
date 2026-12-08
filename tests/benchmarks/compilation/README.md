# Compilation scalability harness

This is opt-in BUILD.0 research. The canonical
[investigation and methodology](../../../docs/research/compilation-scalability.md)
describe the current compiler and the limits of the measurements. No scale
matrix runs in ordinary PR validation.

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
  historical producer semantics, reconstruct raw compiler observations and
  reconcile the configured experiment inventory independently of producer
  qualification. Historical hosted verification additionally binds the full
  requested matrix and reconciles observed outcomes with the execution ledger.
  See [BUILD.0a / BUILD.0b contracts and limits](../../../docs/research/compilation-scalability/evidence-validation.md).
- `calibrate.py`: native 2×2 profile-on/off and sampler-on/off overhead experiment.
- `validate_calibration.py`: independently checks the retained calibration
  inventory, process/profile/diagnostic observations and derived ratios.
- `components.py`: explicitly provisioned pinned musl body probes. These are
  custom-entry upstream components, not qualified complete applications.

## Lightweight checks

```sh
python3 -B -m unittest discover -s tests/benchmarks/compilation -p 'test_*.py'
```

`test_harness.py` and `test_summary.py` run in ordinary CTest without live
process-table access. The summary entry also loads the inventory, raw-observation,
calibration and historical-contract negative controls. These include deterministic Darwin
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
semantic and negative controls remain required. Each BUILD Git operation has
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
does not require process listing. Earlier v1 reports retain their original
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
