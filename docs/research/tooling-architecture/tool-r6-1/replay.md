# Reproducing the local review

Use native Darwin arm64 with the Homebrew Python installations from the [matrix](README.md#local-registration-results), CMake/CTest 4.5.1, the complete LLVM 23.1.5 distribution and the existing build venv with Conan 2.34.0 and Unicorn 2.1.4. Use a private writable copy of a populated Conan cache. No remote provision, application campaign or hosted allocation is needed. Run serially with application-track priority.

Follow [R6 input preparation](../tool-r6/validation.md#reproduction) for the offline toolchain, caches, historical views, venv, `DIRECT`, `LLVM_CONFIG` and `LLVM_DIR`. Keep `OUT` fresh, private and outside the checkout. Use physical paths. Export `I` at `137e807`, `R5` at `016ab9f`, `CURRENT` at `02fd39b` and `ACCEPTED` at `7c2784c`. Set `D` to the absolute `docs/research/tooling-architecture` directory in the review checkout, `R=$D/tool-r4`, `S=$D/tool-r5`, `L=$D/tool-r6` and `U=$D/tool-r6-1`. Export `W` as an additional clean, detached linked checkout at `8fccb4c` reserved for the sealed tests. Keep the pinned Go driver and supported venv first on PATH. Use a separate disposable checkout initially at `926f4cf` for the following commands.

## Baseline and registration

```sh
export CMAKE_BUILD_PARALLEL_LEVEL=2 CTEST_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=2
mkdir "$OUT/baseline"
( export OUT="$OUT/baseline"
  "$VIRTUAL_ENV/bin/python" -B docs/research/tooling-architecture/tool-r6/interpreter.py
) > "$OUT/baseline.json"
for preset in dev release sanitize; do
  config=Debug
  if test "$preset" = release; then config=Release; fi
  BUILD_ROOT="$OUT/recheck" make provision PRESET="$preset" CACHE_ONLY=1
  BUILD_ROOT="$OUT/recheck" make configure PRESET="$preset" BUILD_TESTING=ON \
    CMAKE_ARGS="-DPython3_EXECUTABLE=\"$VIRTUAL_ENV/bin/python\""
  ctest --test-dir "$OUT/recheck/$preset" -C "$config" --show-only=json-v1 > "$OUT/$preset.before.json"
done
```

Advance only that clean disposable checkout to the tested implementation at the **same path**. The original review made the two implementation commits there. For replay use `git switch --detach 8fccb4cb73252787a8698d6e520b68be67319c00`. Keep the three caches intact.

```sh
for python in "$DIRECT" "$VIRTUAL_ENV/bin/python" /opt/homebrew/opt/python@3.15/bin/python3.15; do
  "$python" -B tests/integration/test_process_inventory.py -v
done
"$DIRECT" -B "$S/environment.py"
"$VIRTUAL_ENV/bin/python" -B "$S/environment.py"
"$VIRTUAL_ENV/bin/python" -B "$U/registration.py" > "$OUT/registration.json"
FORGE_TEST_PROVISIONING=1 ctest --test-dir "$OUT/recheck/dev" -C Debug \
  -R '^build_provisioning$' --no-tests=error --output-on-failure
```

The driver requires these host spellings, including the observed automatic selection. It asserts that failed configurations reach the specific registration diagnostic. Its private projection comes from the tested Git tree. It restores the workload after each observation. The omission uses the base CMake file, whose only difference is the registration check. Compare digests within each run because private absolute paths change. Never execute a command read from an untrusted inventory.

For the eight focused configuration checks use the actual Dev `build_config` vector.

```sh
python3.12 -B - <<'PY'
import json, os, runpy, sys, unittest
from pathlib import Path
tests = json.loads((Path(os.environ["OUT"]) / "dev.before.json").read_bytes())["tests"]
sys.argv = next(t["command"][2:] for t in tests if t["name"] == "build_config")
case = runpy.run_path(sys.argv[0])["BuildConfig"]
checks = ("test_native_gate_worker_validation", "test_native_qualification_evidence",
          "test_nested_worker_environment", "test_runtime_only_rejects_named_preset_before_provisioning",
          "test_config_selector_and_invalid_explicit_package", "test_core_runtime_ir_uses_optional_tools_from_selected_package",
          "test_core_abi_observation_requires_only_selected_clang", "test_unprovisioned_cli_ignores_global_package")
result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(map(case, checks)))
sys.exit(not result.wasSuccessful())
PY
```

For exclusion checks use another fresh `BUILD_ROOT`. Select the venv's framework `sys._base_executable` with `-DPython3_EXECUTABLE`. Provision Dev, lint and Xcode with `CACHE_ONLY=1` and configure with testing off for Dev and lint and on for Xcode. Configure a separate `-DFORGE_BUILD_CLI=OFF -DBUILD_TESTING=ON` tree with the same interpreter and LLVM package. Configure runtime-only separately with `-DCMAKE_DISABLE_FIND_PACKAGE_Python3=TRUE`. Inspect `ctest --test-dir "$build" -C Debug --show-only=json-v1` for each. None should register grouped commands.

## Existing controls and qualification

Use the [R6 replay environment](../tool-r6/replay.sh), with `WORKER_REV` equal to the tested implementation. Run the applicable commands below instead of the historical script's hard-coded R6 revision checks. Retain the original comparator pins. Use the direct launcher for R5 preflight because its existing fixture relocates paths containing `/build/`.

```sh
export WORKER_REV=$(git -C "$W" rev-parse HEAD)
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS= GOEXPERIMENT= GOPROXY=off GOSUMDB=off
export CGO_ENABLED=0 GOMAXPROCS=2 PYTHONDONTWRITEBYTECODE=1 R5_STAGE=1
( cd "$W/tools"
  go build -trimpath -mod=vendor -buildvcs=false -o "$OUT/worker" ./ctest-junit
  go test -count=1 -mod=vendor -buildvcs=false ./...
)
python3.12 -B "$D/junit-policy/selection_checks.py" --binary "$OUT/worker"
python3.12 -B "$R/corpus.py" "$OUT/bare.json" "$OUT/worker"
"$DIRECT" -B "$S/preflight.py" > "$OUT/preflight.json"
python3.12 -B "$S/stages.py" "$OUT/stages-bare.json" "$OUT/worker"
python3.12 -B "$S/session.py"
python3.12 -B "$L/live_corpus.py"
python3.12 -B "$L/boundaries.py"
python3.12 -B "$S/omit.py" > "$OUT/stage-omissions.json"
python3.12 -B "$R/omissions.py" "$OUT/omissions.json"
python3.12 -B "$L/controls.py"
```

From the tested implementation, preserve both nonzero candidate suite exits for comparison. The [assessment](assessment.py) rejects errors, skips and any changed assertion.

```sh
compare_suites() {
  for suite in test_coverage test_qualification_evidence; do
    rc=0
    (cd "$1" && python3.12 -B "tests/differential/$suite.py" -v) > "$OUT/$2.$suite.log" 2>&1 || rc=$?
    test "$rc" = "$3" || return 1
  done
}
compare_suites "$CURRENT" main 0
compare_suites "$ACCEPTED" r6 1
compare_suites "$PWD" r61 1
base=$(git -C "$CURRENT" rev-parse HEAD)
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json > "$OUT/structural.json"
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json > "$OUT/historical.json"
python3.12 -B "$U/assessment.py" > "$OUT/qualification.json"
python3.12 -B tests/differential/test_coverage.py StageOrchestrationTests -v
python3.12 -B tests/differential/test_workspace.py -v
python3.12 -B tests/differential/test_workspace_reference.py -v
export BUILD_ROOT="$OUT/quality"
make format-check
actionlint
make provision PRESET=lint CACHE_ONLY=1
make lint
git diff --check 926f4cf63af4954e0714babbeea0f9800341889c
```
