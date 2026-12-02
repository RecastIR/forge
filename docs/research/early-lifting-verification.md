# Historical function verification and fastgron probe

These results record earlier verification of selected functions. The
[testing guide](../testing.md#function-level-verification) describes the
current test suites.

## Arithmetic and Unicorn comparisons

The arithmetic comparison used 272 boundary and seeded random input
pairs per case.

On Apple Silicon, 30 fixture cases passed all 8,160 source-reference comparisons before optimization and all 8,160 after optimization. The optimized native functions also matched all 8,160 independent Unicorn 2.1.4 results. As a negative check, substituting JL for JLE in the linked PE failed on input `(0, 0)` under both normal Python and `PYTHONOPTIMIZE=1`.

## fastgron v0.7.7

The pinned Windows fastgron v0.7.7 executable (SHA-256 `1c18064f88804a0519fa51d9a4755bd25b7b73d16e28bddf24e3e1688480eb47`) produced 235 valid ranges and no analysis findings. LLVM resolved `0x29c50` to `std::ctype<char>::do_widen(char) const` at `locale_facets.h:1092`. Its bytes `89 d0 c3` lifted and compiled to ARM64. The signatureless form models the EDX-to-EAX move and zero-extension. That C++ member function has a different prototype from the fixture wrapper. [fastgron v0.7.7 release](https://github.com/adamritter/fastgron/releases/tag/v0.7.7)

The following commands reproduce the inspection and compilation steps
with that input in the repository root and `LLVM_CONFIG` selected as in
the [build guide](../building.md#llvm-and-host-tools).

```sh
llvm_bin="$("$LLVM_CONFIG" --bindir)"
build/dev/forge analyze fastgron.exe --functions --format json --strict
build/dev/forge lift fastgron.exe --rva 0x29c50 --output build/dev/fastgron.ll
"$llvm_bin/llc" -filetype=obj build/dev/fastgron.ll -o build/dev/fastgron.o
"$llvm_bin/llvm-objdump" -d build/dev/fastgron.o
```
