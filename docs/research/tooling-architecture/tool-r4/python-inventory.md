# Python dependencies at the R4 report boundary

**The new completed-report operation executes zero project-owned Python files.** The worker parses one XML report and validates typed observations against an explicit preflight capture, preset and run ID. Command vectors naming Python are evidence to compare and hash. R4 never runs those commands. The embedded selection and the canonical process and lazy lift inventories are JSON.

The [sealed entry](../../../../tools/sealed-ctest.sh) uses host utilities to check the independently held owner identity. [The owner](../../../../tools/internal/ctestsession/lifetime.go) rechecks applicability and the worker under the shared lock, then replaces its own image with that worker. The [Darwin trace](lifecycle.md#native-observations) observed owner and worker after compiler and cache removal. Its observation starts after the entry shell's check. The [guard inventory](qualification.json) lists nine Python paths under `projection.guard_hashed_python`. Their bytes affect session applicability. None is imported by the Go owner or worker.

| Remaining operation | Active Python responsibility |
| --- | --- |
| Native and Release gates | [The shell](../../../../tools/test-forge.sh) can generate the run identity through inline Python, invokes [native_oracles.py](../../../../tools/native_oracles.py) after CTest and retains its failed-Make diagnostic call. Release filter selection stays on Python. |
| Gate imports | The candidate gate imports [ctest_selections.py](../../../../tests/integration/ctest_selections.py), [lift_inventory.py](../../../../tests/integration/lift_inventory.py) and [process_inventory.py](../../../../tests/integration/process_inventory.py). An isolated CPython import found exactly these three other repository modules. Main declares the selection in Python. Both require the 57 mandatory and 89 configured native tests, or the seven Release tests. |
| Build, capture and execution | [workflow.py](../../../../cmake/workflow.py) retains active preflight. Python PE generation, lift and process test commands remain owned by the CTest registration. [Process execution](../../../../tests/integration/process_execution.py) retains run ownership, progress and command identity. Neither a successful report nor a matching digest proves settlement. |
| Independent evidence | [Host record and verification](../../../../tools/host_evidence.py), [trials](../../../../tools/qualify-native-ctest.py), [matched hosts](../../../../tests/differential/compare_hosts.py), [aggregate coverage](../../../../tests/differential/coverage_report.py) and [qualification](../../../../tests/differential/qualification_evidence.py) retain separate reads and decisions. Independent reference producers and their Python dependencies remain required. |
| Development and research | [The historical verifier](../../../../tools/provision_ctest_junit.py) remains Python. [Its wrapper](../../../../tools/build-ctest-junit.sh) keeps archive and compiler probes and directs combined-reader users to sealed provisioning. Replay mutable v2 at the documented historical checkout. The R4 differential, mutation, lifecycle, measurement and assessment harnesses require Python only for research. |

No active caller was retired. Packaging hooks, CMake interpreter discovery, setup actions, Conan and the Unicorn reference environment remain outside this operation. The [R1 census](../tool-r1/retirement.md) covers the wider historical project.

Reproduce the gate import observation from the combined checkout with CPython 3.12.

```sh
python3.12 -I -B - <<'PY'
from pathlib import Path
import runpy
import sys
root = Path.cwd()
gate = runpy.run_path("tools/native_oracles.py", run_name="report_gate_inventory")
for module in tuple(sys.modules.values()):
    filename = getattr(module, "__file__", None)
    if filename:
        path = Path(filename).resolve()
        if path.is_file() and path.is_relative_to(root):
            print(path.relative_to(root))
print(*(len(gate[k]) for k in ("REQUIRED", "NATIVE_TESTS", "RELEASE_REQUIRED")))
PY
```
