# Local replay and validation

This record covers the local preparation before allocation. The subsequent
[hosted attempt](attempt-1/README.md) has separate producers and replay instructions.

## Reopen the retained bytes

Run from the repository root on Linux, with Python 3.12. [inputs.zip](evidence/inputs.zip)
contains one exact PE of each byte-identical pair for the two proposed producers.
[local.tar.xz](evidence/local.tar.xz) contains 163 checksummed files including build logs,
LLVM reports and modules, ARM64 objects, original-site ledgers, supplemental Linux executables,
requests, raw stdout/stderr, lifecycle and process receipts, controls, failed checks and reruns.
[preparation.json](evidence/preparation.json) identifies every build, graph, compiler input and static object.
Use the exact supplemental producer to reopen its original receipt format and source identities.

```sh
set -eu
A=docs/research/application-workloads/a1-2
(cd "$A/evidence" && sha256sum -c SHA256SUMS)
mkdir -p build/tmp
out=$(mktemp -d "$PWD/build/tmp/a12-replay-XXXXXX")
tar -xJf "$A/evidence/local.tar.xz" -C "$out"
(cd "$out" && sha256sum -c SHA256SUMS)
python3 -m zipfile -e "$A/evidence/inputs.zip" "$out/inputs"
git worktree add --detach "$out/producer" f49afd461c0dfc5c7c7c534b1b2975b706fc1495
python3 -B - "$out/producer/$A" "$out" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import adler as a
root = Path(sys.argv[2])
run = "supplemental-f49afd461c0dfc5c7c7c534b1b2975b706fc1495"
a.verify_bundle(root / "linux", "linux", run, "dc398ed94a77fa273484083850d68cf3113c40f1d8f66288ba2c60400b8dbe55")
for config in a.PES:
    a.pe_file(root / "inputs", config)
    rows = a.descriptor(root / "prepared" / config / "lifted.ll", config)
    for variant in a.VARIANTS:
        path = root / "linux" / config / variant
        receipt = a.completed(path)
        expected = a.identity(run, config, "linux-" + variant, a.sha(path / "linux"))
        actual = a.workspace_wire(a.streams(path, receipt), receipt, expected,
                                  (path / "lifecycle.jsonl").read_bytes(), rows)
        a.verify_wire(actual)
        a.require(actual.stdout == (path / "a1v1.bin").read_bytes(), "adapter bytes differ")
        print(config, variant, "10 supplemental records verified")
PY
```

## Reproduce from source

Use a clean checkout. Fetch the two non-ancestral CI.6 commits named in [prepare.py](prepare.py)
and the three source revisions in [the historical pilot ledger](../../guest-instruction-qualification/captures.json)
when absent. The initial historical check exited 2 for missing commits. After fetching them both
qualification modes passed with zero validation failures and zero changes requiring review.

Follow the [A1.1 rebuild](../../../../tests/differential/workloads/zlib-adler32/README.md#rebuild).
Here the Dockerfile's toolchain stage alone was explicitly provisioned, then all four captures
used the documented read-only mounts, no network, no pulls, host UID/GID and fresh output
directories. Set `output` to the resulting directory with Debug-1 through Release-2 and record
`python3 -B tests/differential/fixture_images.py --id toolchain > "$output/image.txt"`.
Re-run the corpus byte comparison. The four builds took 6.452, 7.378, 7.021 and 6.329 seconds.
The memory.peak files reflect a shared cgroup with concurrent toolchain extraction. They cannot
establish individual container peaks.

The local Docker image ID differs from A1.1. All four packages.tsv, inputs.sha256 and
gcc-options.txt files matched the original receipts exactly. The three compile commands matched
after substituting only the mapped output directory. The A1.1 source checksum list matched
112/113 paths. The changed fixture CMake file adds the separate CPU and workspace fixture
targets. Its integrated contents match CI.6 and the unchanged A1 target produced both exact PEs.

Linux x86-64, GCC 14, Python 3.12.14, Unicorn 2.1.4, CMake 4.5.1 and Ninja were used.
The official LLVM 23.1.5 Linux X64 tar.xz SHA-256 was
`f72edb0b36580ece7f52e23858f00c18fad4e87395ea7ad05d7e55c39f8fc78a`.
Put the selected LLVM bin and virtual environment on PATH and set LLVM_CONFIG.
The local core build follows [EXEC's procedure](../a1-exec1/validation.md).

```sh
set -eu
A=docs/research/application-workloads/a1-2
core=build/tmp/core-dev
cmake -S . -B "$core" -G Ninja -DFORGE_BUILD_CLI=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=-fno-rtti \
  -DPython3_EXECUTABLE="$(command -v python)" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_PROJECT_Forge_INCLUDE="$PWD/docs/research/application-workloads/a1-1/observe.cmake"
cmake --build "$core" --target a1_static_observer lift_contract runtime_contract runtime_memory_qualification -j3
python -B "$A/prepare.py" "$output" "$core" build/tmp/checked
python -B "$A/capture.py" linux "$output" build/tmp/supplemental --prepared build/tmp/checked --core "$core"
```

The local core build reused the frozen Forge CLI container and function metadata only.
The observer, LLVM inspection, disassembly, linked table check, independent graph walk and
checked lift ran afresh. Preparation took 2.443 s, 1.223 child CPU seconds and 214700 KiB
peak child RSS. The static target was `arm64-apple-macosx11.0.0`. Supplemental execution
explicitly used llc's Linux x64 override after LLVM verification. The four build/execution
attempts consumed 2.381 cumulative child CPU seconds and 59464 KiB maximum child RSS.
The archive stores checked/ under prepared/ and supplemental/ under linux/.
An independent output-directory replay changed only the first ModuleID path comment in each
optimized module. The canonical modules, graphs, ledgers and all four ARM64 objects remained
byte-identical. Each compiler-input hash includes the original comment.
The per-process elapsed times include capture and cleanup. No timing comparison is inferred.

## Checks

```sh
base=8ad875fa00ec1c9030191f0a828325993e09a683
python -B "$A/test_adler.py"
python -B tests/differential/qualification.py --structural-only --base-ref "$base" --format json
python -B tests/differential/qualification.py --base-ref "$base" --format json
docker-init -s -- python -B tests/differential/test_differential.py
docker-init -s -- ctest --test-dir "$core" --output-on-failure \
  -R '^(workspace_observations|workspace_reference|windows_fixture_shape|imul_reference|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|differential_coverage|windows_reference_lifecycle|cpp_style)$'
ctest --test-dir "$core" -R '^(runtime_memory_qualification|runtime_contract|lift_contract)$' --output-on-failure
make format-check
make lint
```

- Nine synthetic test groups passed. Each mutation enters the normal admission functions.
  These include a checksum bit-16 change preserving exit and low byte, separate returned/stored
  status, guards, consumed and unused bytes, reserved byte, stale input, missing/truncated/
  duplicate/reordered records, backing, role, run, PE, configuration, corpus, observer, host,
  product, manifest, architecture, and both retirement boundaries. Windows stream digest
  metadata is refreshed on semantic mutations. The test directory is transient.
- Differential tests ran 73 with one skip. Core CTest passed 4/4 including fixture setup.
  The first selection passed 9/10. The denied-process-listing control left cleanup unconfirmed
  twice, including outside the sandbox. PID 1 was tail and unreaped orphan Python children
  were present. The installed docker-init subreaper restored normal orphan reaping.
  The unchanged lifecycle test and final 10/10 selection passed. Windows-only cases still
  require Windows. The first failures remain in selected.log and lifecycle.log.
- Formatting passed. Full lint is unavailable. The managed lint preset supports Linux ARM64,
  and `make lint LINT_DATABASE=build/tmp/core-dev/compile_commands.json` correctly rejected
  the incomplete core-only inventory. Focused `clang-tidy tests/support/workspace.cpp -- -std=c++20 -Iruntime/include`
  completed with three existing function-size advisories. No C++ source changed.
- No hosted ordinary qualification rerun, sanitizer campaign or native-platform observation
  was made. Retained CI.6 acceptance stays bound to its actual producers.
