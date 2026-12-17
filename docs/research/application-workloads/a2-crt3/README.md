# A2.CRT.3 — qrencode integer conversions

**Local development result.** The three exact `msvcrt.dll` imports resolve in
the managed catalogue. This check used `origin/main` at
`827e96d753a96bbbc25a75735c802431c7b38947`, with no drift from the
[retained admission baseline](../a2-crt1/native/admission.json).
The implementation is at `df22eb1f18f4c75e20d3f87a3093ebdc413a4a73`
and the fixtures at `43b37d137f357b7c1ecef0a29a1264bd86f2357c`.
See the [runtime contract and provisional policy](../../../runtime-architecture.md#managed-msvcrt-integer-conversions).

| Export | Managed observation | Source of the check |
| --- | --- | --- |
| `atoi` | `"0"`, `"1"` and `"-1"` returned `00000000`, `00000001` and `ffffffff`. Only S07 took the negative branch. | [S02, S03 and S07](../../../../tests/differential/workloads/qrencode/scenarios.json) and the [margin check](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L1269-L1319) |
| `strtol` | `"  -0x2a!"` in base 0 returned `ffffffd6` (−42), end at input + 7, seeded errno preserved. | Full guest VA through an unaligned output, delimiter at the last readable byte |
| `strtoul` | `"4294967295x"` and `"4294967296x"` in base 10 both returned `ffffffff` with end at input + 10. Only the latter set errno to 34. | Exact limit versus overflow with a suffix |

The [managed test](../../../../tests/unit/runtime_process.cpp) registers synthetic
function slots at the Debug RVAs `0x293c8`, `0x294c0` and `0x294c8`. It rejects
`atoI` and `ucrtbase.dll!atoi` before a successful retry. The original Debug
call at `0x3c5d` selected `atoi` at `0x293c8`. The other two are
[inventoried imports](../a2-1/readiness.md). Release previously stopped on a
register call at `0x17901`. **Fresh application admission is unmeasured for
both builds.** No exact-candidate static admission tool was available in this
runtime-only worktree. No private PE was needed and qrencode did not run.

The base's 44 service entries retain their positions and metadata. The three
conversions append with unknown returning effects. ARM64 C probes agreed on
the 24 existing layouts and 51 existing declarations. Only the four header
digest words changed in the 376-word compatibility record. Rebuild matching
archives when integrating catalogue or declaration changes.

## Reproduce locally

On Apple Silicon use the [selected LLVM 23.1.5](../../../building.md)
and Python 3.12. Run from this checkout with `LLVM_CONFIG` pointing to
that package's `llvm-config`. Use a fresh probe output directory.

```sh
L="$("$LLVM_CONFIG" --bindir)"
B=build/tmp/runtime-only
cmake -S . -B "$B" -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DFORGE_RUNTIME_IR_TOOLS_DIR="$L"
cmake --build "$B" --parallel 1 --target runtime_contract runtime_process_admission \
  forge_startup runtime_c_smoke runtime_ir_smoke
ctest --test-dir "$B" -j1 --no-tests=error --output-on-failure \
  -R '^(runtime_contract|runtime_process_admission|runtime_c_smoke|runtime_ir_smoke)$'
"$L/clang" --target=arm64-apple-macosx11.0.0 -mcpu=generic -std=c11 \
  -ffreestanding -fno-lto -S -emit-llvm -O0 -Wall -Wextra -Wpedantic \
  -Wconversion -Wshadow -Werror -Iruntime/include -Iruntime/src -I"$B/generated" \
  compiler/probes/native_abi.c -o "$B/native-abi.ll"
"$L/opt" -passes=verify -disable-output "$B/native-abi.ll"
grep -E 'declare .*@forge_rt_msvcrt_(atoi|strtol|strtoul)\(' "$B/native-abi.ll"
"$L/llvm-nm" --defined-only "$B/libforge_runtime.a" | grep -E ' T _forge_rt_msvcrt_(atoi|strtol|strtoul)$'
python3 -B tests/integration/crt_integers.py build build/tmp/crt-integers "$L" "$B/libforge_runtime.a"
```

All four tests passed. A separate Debug runtime-only build with
`-DFORGE_ENABLE_SANITIZERS=ON` passed `runtime_contract` and
`runtime_process_admission`. ASan and UBSan exercised the runtime and
both drivers, including the [forced allocation failure and retry](../../../../tests/unit/runtime_process_admission.cpp).
The instrumented managed C observer produced identical records.

The [driver](../../../../tests/integration/crt_integers.py) emits only operation,
bytes, base and end-pointer selection into `integer-inputs.inc`. The two
[observers](../../../../tests/fixtures/crt-integers.c) receive no expected
results. The host observer calls the real adapters within a managed process.
The Windows build uses the x64 MSVC target, no default libraries, no builtins
and a timestamp of zero. Two builds matched byte for byte. The driver saves
`imports.txt` and `calls.txt` and resolves each disassembled `ff 15` displacement
to an independently parsed IAT slot. One direct call per conversion was present.

| Windows probe | Call RVA | IAT RVA |
| --- | --- | --- |
| `msvcrt.dll!atoi` | `0x1111` | `0x4b60` |
| `msvcrt.dll!strtol` | `0x1140` | `0x4b68` |
| `msvcrt.dll!strtoul` | `0x1162` | `0x4b70` |

The [small assembly caller](../../../../tests/fixtures/executable-crt-integers.s)
passes arguments in RCX, RDX and R8D and checks EAX and both 64-bit end
addresses. It assembled and passed static inspection. Its
[compiler-backed test](../../../../tests/integration/test_executable.py)
has **not run** here.

## Capture later on Windows x64

The local `integers.exe` SHA-256 is
`1ed49914534c6f66024b80932f4cecda5aa1ab46375456b9fb2b1219c30ba795`.
The separate `managed.bin` SHA-256 is
`70460f36fa70508dfc780ca9a6cf17bea59e2458ddfed6e69551f4090a553a6a`.
Keep the local build directory. On an authorized Windows x64 reference machine
use the same checkout, 64-bit Python and just the probe PE in a clean directory.
Run from the repository root, using a new output directory.

```powershell
py -3 -B tests/integration/crt_integers.py capture .\integers.exe 1ed49914534c6f66024b80932f4cecda5aa1ab46375456b9fb2b1219c30ba795 .\capture
```

Keep `capture.json`, `stderr.bin` and `windows.bin` together. The command
checks the PE digest and redirects binary handles without shell text conversion.
It records the OS version, machine, System32 MSVCRT file hash, exit or timeout,
byte count and stream hash. A file hash identifies the system file inspected.
It does not attest which module the loader selected. Invalid-base cases run
last. Preserve partial records if execution stops. Return the capture directory
to the build host and compare it with the retained local output.

```sh
python3 -B tests/integration/crt_integers.py compare build/tmp/crt-integers capture
```

Each of 144 little-endian records is 120 bytes. The six 32-bit fields are
index, result bits, initial errno, initial LastError, final errno and final
LastError. Next come an eight-byte guard, the full 64-byte input, a second
guard, the eight-byte end offset and a final guard. Only the end address is
normalized by subtracting the input VA. An untouched slot stays `UINT64_MAX`.
The driver checks managed bytes against independent expectations before
comparing both streams. It rejects a failed capture, stderr, identity or size
mismatch and any field difference. Local controls rejected a flipped result
bit, wrong offset, errno, LastError, input and guard, and missing or extra bytes.

**No legacy DLL measurement or platform qualification is claimed.** Check
overflow and errno preservation, negative unsigned values, incomplete prefixes,
whitespace and invalid-base handling first. Null input and inaccessible guest
memory are managed fault tests outside this Windows probe. Investigate any
difference before revising the contract.
