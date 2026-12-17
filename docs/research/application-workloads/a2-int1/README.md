# A2.INT.1 — Managed qrencode startup and margin parsing

The [managed regression](../../../../tests/unit/runtime_process.cpp) uses the
[argument lists](../../../../tests/differential/workloads/qrencode/scenarios.json)
and a synthetic image. It registers three calls and the protected `__argv` data
slot. The invocation uses the catalogue's native C adapters. The opaque guest
function addresses are checked as data. No guest instructions were lifted or run.

| Case | Guest `argv[4]` | Signed `atoi` | `margin < 0` | Mutated CRT entry | Win32 lookup of `forge` |
| --- | --- | ---: | --- | --- | --- |
| S07 | `-1` | −1 | taken | `FORGE=! b` | `a b`, NUL, length 3 |
| S02 | `0` | 0 | skipped | `FORGE=! b` | `a b`, NUL, length 3 |

Each row runs in a separate managed process. Within a row, the six argument
strings, terminating null pointer and the guest vector returned by
`__getmainargs` are checked through the data slot and writable cell before
the conversion. The argument address comes from the vector. The test also
checks a failed registration and retry, preserved errno and LastError, and a
guard beyond the UTF-16LE terminator. The separate two-argument isolation and
five-argument environment cases must return distinct completion values.

## Revisions and independent review

The base was `827e96d753a96bbbc25a75735c802431c7b38947`. The integrated
code and fixtures are at `2120e479a422730e9ce08b58467b54e997a99a5e` with the following
source revisions.

| Input | Reviewed head |
| --- | --- |
| [#143](https://github.com/RecastIR/forge/pull/143) | `1b15c9b8b1e65b5fe22391bf708bc8a98fd7e1b2` |
| [#144](https://github.com/RecastIR/forge/pull/144) | `ce1511c871241dce27b964960afa6a4e0add950d` |
| [#145](https://github.com/RecastIR/forge/pull/145) | `933bbe7b17671daa2dab2a0ba69d4e945e0b7f18` |

The independent review of #145 found no blocking defect under the
[provisional conversion policy](../../../runtime-architecture.md#managed-msvcrt-integer-conversions).
It traced the real import lookup, pending invocation, 1 MiB scan including
lookahead, signed limits, unsigned negation, saturation through the stopping
byte and the eight-byte guest end pointer. Reads precede overlapping writes.
Failed preparation leaves the result, end pointer and mapped errno unchanged.
The injection test succeeds on retry.

A separate calculation used prefix and digit matching and arbitrary-precision
integers to check all 144 expected results, end offsets and errno outcomes.
The pinned and integrated managed observers returned identical 17,280-byte
streams with SHA-256 `70460f36fa70508dfc780ca9a6cf17bea59e2458ddfed6e69551f4090a553a6a`.
The comparison also rejected all eight damaged streams.

The original 44 catalogue entries kept their metadata. Entries 44–47 are
`GetEnvironmentVariableW`, `atoi`, `strtol` and `strtoul`. Data kind 5 is
`__argv`. Unsupported environment names and argv aliases retain status
suffixes 21 and 22. The ARM64 target C probe preserved 24 layouts and 51
existing declarations, adding four declarations. Only the four header digest
words changed in the 376-word record. Both freshly built archives matched it.

## Bounded reproduction

Use an existing LLVM 23.1.5 installation on Apple Silicon, Python 3.12 and
a fresh temporary build directory. Run from the repository root.

```sh
set -e
L="$("$LLVM_CONFIG" --bindir)"
T="$PWD/build/tmp"
B="$T/runtime-only"
cmake -S . -B "$B" -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DFORGE_RUNTIME_IR_TOOLS_DIR="$L"
cmake --build "$B" --parallel 1 --target forge_runtime forge_startup \
  runtime_process_admission runtime_startup_contract runtime_c_smoke runtime_ir_smoke runtime_transfer_probe
ctest --test-dir "$B" -j1 --timeout 60 --no-tests=error --output-on-failure \
  -R '^(runtime_process_admission|runtime_startup_contract|runtime_c_smoke|runtime_ir_smoke)$'
```

The focused drivers below exercise the selected unit functions without the
large address reservations in the aggregate commitment suite. The transfer
probe belongs only to the memory driver.

```sh
cat > "$T/process.cpp" <<'CPP'
#include "runtime_process.cpp"
int main() {
    checkRegistration();
    checkParameters();
    checkComparison();
    integers::checkImports();
    checkEnvironment();
    checkCrtArguments();
    checkManagedMargins();
    checkFunctionImports();
    checkCrtInputConsumers();
    checkIsolation();
    checkFaultCleanup();
}
CPP
cat > "$T/memory.cpp" <<'CPP'
#include "runtime_memory.cpp"
int main() {
    testSegments();
    testBoundedServiceBuffer();
    testRangeBoundaries();
    testMsvcrtBytes();
    testStringLimitAndOverflow();
}
CPP
cat > "$T/charge.cpp" <<'CPP'
#include "runtime_commitment.cpp"
int main() { testParameterCharge(); }
CPP
for test in process memory charge; do
    set --
    if [ "$test" = memory ]; then
        set -- "$B/tests/CMakeFiles/runtime_transfer_probe.dir/__/runtime/src/core/guest_memory.cpp.o"
    fi
    xcrun clang++ -std=c++20 -O1 -arch arm64 -Wall -Wextra -Wpedantic -Wconversion -Wshadow \
      -Werror -Itests/unit -Iruntime/include "$T/$test.cpp" "$@" "$B/libforge_runtime.a" -o "$T/$test"
    python3.12 -B -c 'import subprocess,sys; subprocess.run([sys.argv[1]],timeout=30,check=True)' "$T/$test"
    echo "$test PASS"
done
PYTHONPATH=tests/integration python3.12 -B -m unittest -v \
  test_service_abi.EnvironmentRecords test_service_abi.ArgvRecords
```

The [argv fixture](../../../../tests/differential/fixtures/startup/README.md#legacy-argv-data-probe)
and [environment fixture](../../../runtime-architecture.md#win32-environment-lookup)
built identically twice. Mock children exercised both argv backends with a
non-ASCII parent variable. A one-row EAX difference, nonzero exit and stderr
each failed comparison with all seven rows recoverable. The
[integer probe](../a2-crt3/README.md#reproduce-locally) also reproduced its
pinned PE. Only static PE inspection and the local managed observer ran.

## Remaining evidence

Fresh Debug and Release application admission are unmeasured. Neither
qrencode image was used. Legacy MSVCRT entry state, pointer identity on
repeated calls, overwrites, aliases, overflow, invalid bases, incomplete
prefixes and error state still need independent Windows observations. Win32
empty values, duplicate order and non-missing LastError remain open. Preserve
the [comparison rules](../../../runtime-architecture.md#win32-environment-lookup)
for unspecified buffer bytes. No Windows, lifted-native or hosted execution
was part of this check.
