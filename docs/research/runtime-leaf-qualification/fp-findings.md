# Floating-point qualification notes

This record explains the original FP experiment, local evidence, and the
[Windows-referenced comparison](fp-windows-comparison.json). The
[main report](../runtime-leaf-qualification.md) owns the project-level adoption
decision. [fp-linux.json](fp-linux.json) contains the native Linux, clean-replay,
sanitizer and PE cross-build receipts; those particular stages are **not**
Windows, Darwin, Forge or DLL-provider execution. The separately captured
Windows, Darwin and Wine observations below retain their own identities.

## Selected contract and admission

The selected operation is the named `fmax` export of **System32 `ucrtbase.dll`**,
with signature `double fmax(double, double)`. The original Windows harness
requires that `GetProcAddress` resolve into that same loaded module, verifies
its path, file version and SHA-256, and records the function RVA. It separately
reports whether System32 `msvcrt.dll` exports `fmax`; export availability in one
family is never inferred from the other. It does not replace a legacy MSVCRT
contract with UCRT under the same name.

At the language layer, the publicly available C11 committee draft N1570,
§7.12.12.2, specifies the numeric maximum; Annex F.10.9.2 describes one-NaN
selection and exact rounding-independent results. Footnote 374 does not impose
a universal signed-zero tie rule. Annex F.2.1 explicitly leaves signaling-NaN
behavior outside that specification. Consequently the signaling, payload and
zero-bit observations below are an intentionally narrower **binary-runtime
profile**, not claims of universal C requirements. [C11 draft N1570][U6]

Microsoft documents an exact maximum result independent of rounding, one-NaN
selection of the other operand, and a NaN when both operands are NaNs. It excludes
the `_matherr` error route. Its function page does not settle every NaN payload,
signaling-NaN, signed-zero tie, or sticky-flag detail tested here. Those are
observations of the identified implementation, separately from the documented
numeric contract. [Microsoft fmax reference][U1]

The Windows x64 call uses binary64 arguments in XMM0 and XMM1 and returns the
binary64 result in XMM0. MXCSR control fields and exception-status fields have
different ABI preservation rules; restoring a host C environment cannot stand
in for an unrepresented guest environment. The four rounding modes and seeded
sticky flags are controlled experiment configurations, not a claim that arbitrary
callers may ignore Windows ABI environment obligations. [Windows x64 ABI][U2]

Current source does not bind this export. The shared
[service signature](../../../runtime/include/forge/service_signature.h)
explicitly rejects `Value::Float` because it requires XMM lowering. The
[execution context](../../../compiler/src/lift/execution_context.h) and
[EXEC research](../guest-execution-state-research.md) have no complete guest
SIMD/x87/MXCSR status/control representation. A pure scalar function with no
pointer arguments therefore still lacks two concrete integration capabilities:
its **guest FP call/result ABI** and its **guest-visible FP state contract**.
Neither native forwarding nor renamed source bypasses those requirements.

## Original fixture and observation model

[fp_harness.c](fp_harness.c) reads twenty **hexadecimal integer bit patterns**
from a runtime input file. There is no Python float conversion or decimal
serialization. The corpus contains ordinary positive/negative finite numbers,
equal operands, both zeros and infinities, minimum normal values, minimum and
maximum subnormals of both signs, and quiet/signaling NaNs with distinct signs
and payloads. All 400 ordered pairs run in four rounding modes with both clear
flags and a pre-existing divide-by-zero flag.

Each build executes 3,200 cases for each of five variants:

| Variant | Purpose |
| --- | --- |
| Dynamically resolved `fmax` | Selected native runtime reference for that environment |
| Unchanged musl scalar source, macro-renamed | Candidate source reuse under the recorded compiler and native headers |
| `x > y ? x : y` | Deliberately incomplete test-only substitution |
| Left identity | Check that transfers/call/result capture preserve the left operand, including signaling NaNs |
| Right identity | Equivalent check for the other argument position |

An indirect call through a volatile function pointer prevents constant folding
or builtin replacement of the operation. `invoke` uses C union representation
transfers and returns the result as integer bits. The two identity controls
exercise the same ABI path and make any observed quieting or FP flag changes in
that path visible. Source and harness are separate translation units; LTO and
fast-math are not enabled. GCC uses `-frounding-math -ftrapping-math`; Clang uses
`-ffp-model=strict`; both use `-fno-builtin` and `-fno-fast-math` at O0 and O2.

The records preserve exact result bits, portable flag bits, actual rounding-mode
values, raw MXCSR on x64 or FPCR on ARM64, the selected runtime's errno, the
harness runtime's errno, and Windows last error. The selected Windows errno
pointer is resolved from the same UCRT instance as `fmax`. Host error state is
not a substitute for Forge guest state. The captured environment masks
exceptions; unmasked FP traps, SEH dispatch and exception resumption are outside
this experiment. Each call starts from the platform's default fenv before the
selected rounding and seed are applied. Alternate flush-to-zero and
denormals-are-zero controls are not exercised. Raw x87 status/control and ARM64
FPSR are not captured independently; portable `fetestexcept` results and raw
MXCSR or FPCR are the recorded state boundaries.

The portable flag encoding does not include x86's denormal-operand status bit.
`fp_compare.py` therefore compares added and lost MXCSR status bits separately
when both sides execute on x64. It compares each call with its own raw baseline:
the reference runtimes' `feraiseexcept(FE_DIVBYZERO)` implementations can seed
different hardware units even when `fetestexcept` reports the same logical
flag. A raw-register difference inherited from that setup is not attributed to
`fmax`. On ARM64, a matching portable flag vector still does not qualify absent
x86 denormal status, x87 state, or guest control/masking semantics.

`numerical_class_differ` counts a finite/infinity numerical mismatch or a change
between NaN and non-NaN. It deliberately groups NaNs for this one metric. It is
**not numerical equality of NaNs**: exact bits, signaling/quiet class, payload,
sign and exception flags remain separate evidence. Signed zero is also compared
separately from ordinary numeric equality. Every result vector has a hash, and
[fp_compare.py](fp_compare.py) requires matching input, original fixture and
upstream identities before comparing it with the actual Windows reference.

## Local measured results

Linux x86_64, glibc 2.41, GCC 14.2.0, selected `libm.so.6` identity and all
artifact hashes are recorded in [fp-linux.json](fp-linux.json). Both optimization
levels produce the same observations:

| Candidate versus this Linux runtime | Exact result-bit differences / 3,200 | Numeric/NaN-class differences | NaN-class differences | Signed-zero differences | Portable fenv flag differences |
| --- | ---: | ---: | ---: | ---: | ---: |
| musl source | 616 | 512 | 576 | 8 | 32 |
| Ordinary-comparison negative control | 864 | 512 | 832 | 0 | 544 |

The columns overlap and must not be added. These 3,200 cases are the 400 ordered
pairs repeated over the eight environment settings; they are not 3,200 distinct
numeric pairs. Both identity controls have zero bit or flag mismatches across
their 6,400 calls per build. All five variants preserve both errno sentinels and
the seeded flag in this local run. Native Linux has no Windows last-error slot.

For example, local glibc returns negative zero for `fmax(+0, -0)`, while the
examined musl source returns positive zero. With a signaling NaN as the second
operand, glibc can return a quieted NaN while musl returns the ordinary first
operand. The negative control also incorrectly retains a second quiet NaN when
the first operand is an ordinary number. These observations discriminate real
substitutions; they do not identify the correct Windows result.

Two clean disposable runs reproduce the native executable, object and full
result-vector hashes at each optimization level. Both the harness and musl
object are instrumented and exercised by ASan/UBSan; the system libraries are
not instrumented. The first default sanitizer run ended in a LeakSanitizer
fatal diagnostic. That attempt and its input hashes remain in the receipt. The
successful repeat explicitly uses `ASAN_OPTIONS=detect_leaks=0`; it establishes
ASan/UBSan coverage, not a successful leak-sanitizer run or a root cause for the
earlier failure.

## Actual Windows, Darwin and Wine comparisons

The actual Windows reference is Server 2022 Datacenter build 20348.5870,
System32 UCRT 10.0.20348.5756, SHA-256
`d06d0a421398fb663c6c49586e09774143460fdb1dce489aa9844846b9398555`.
The resolved `fmax` RVA is `0x540a0`; the separately inspected legacy MSVCRT
does not export `fmax`. The Windows source producer is LLVM-mingw 20240619,
Clang 18.1.8. Exact executable/object/compiler/fixture identities are retained in
[the full Windows projection](fp-windows-vectors.json).

The Darwin reference executed on macOS 26.7.2, build 25G332, ARM64, with Apple
Clang 21.0.0 and SDK 26.5 build 25F70. Its host function resolved to
`/usr/lib/system/libsystem_m.dylib`, offset `0x6a80`. The dylib lives in the dyld
shared cache: no invented standalone-file digest is supplied. OS, SDK, compiler,
resolved-image and fixture identity delimit this observation.
[Darwin projection](fp-darwin-vectors.json)

Wine executes the **same identified Windows binaries** under the existing
repository Wine 8.0 Debian reference image. It uses Wine's UCRT, not Microsoft's
DLL. The Wine UCRT file hash and resolved RVA are retained separately.
[Wine projection](fp-wine-vectors.json)

All rows below compare with the selected **Windows UCRT**, at both O0 and O2,
with 3,200 cases per row/build. Counts overlap and must not be added:

| Executed candidate | Exact result-bit differences | Numeric/NaN-class differences | Portable fenv flag differences | Added MXCSR status differences |
| --- | ---: | ---: | ---: | ---: |
| Windows-compiled musl on Windows | 0 | 0 | 576 | 1,088 |
| Darwin native `fmax` | 608 | 512 | 32 | Not an x64 state comparison |
| Darwin-compiled musl | 0 | 0 | 0 | Not an x64 state comparison |
| Wine UCRT `fmax` | 0 | 0 | 576 | 640 |
| Windows-compiled musl on Wine | 0 | 0 | 576 | 1,088 |
| Linux glibc `fmax` | 616 | 512 | 32 | 160 |
| Linux GCC-compiled musl | 0 | 0 | 0 | 0 |

The apparent disagreement with the earlier Linux table is intentional: that
table compares musl with **local glibc**. This table compares each candidate
with **Windows UCRT**. Linux musl's matching bounded vector does not establish
Darwin execution, and Darwin musl's matching bits/portable flags do not establish
guest XMM, x87 or MXCSR behavior in Forge.

In the Windows source comparison, 72 of the 400 ordered pairs acquire different
portable invalid flags, repeated over eight environment settings. The selected
UCRT raises invalid for a first signaling NaN, or for a second signaling NaN
after a non-NaN first operand. The compiled source's integer classification does
not. A first quiet NaN can return a second signaling NaN without classifying it;
that short-circuit behavior and the unquieted result bits are retained, not
canonicalized. Both errno locations, last error and existing flags remain intact.

The Windows source additionally misses the observed denormal-operand status on
576 cases; 64 overlap the invalid differences, yielding 1,088 added-MXCSR-status
differences. Wine UCRT misses 576 invalid and 128 denormal observations, with
64 overlapping cases. Thus Wine agreement on result bits and portable flags
between its UCRT and the source would still falsely qualify the Windows profile.
The cross-comparator retains the finer machine-state differences as well.

The Windows and Linux fenv implementations establish the divide-by-zero seed in
different hardware status units. In 1,600 seeded Linux cases the initial MXCSR
status differs from the Windows setup, although the logical fenv seed agrees.
Those are recorded setup differences. The comparison uses each call's added and
lost status bits, and does not erase a function's observed effects. None of the
compared x64 candidates loses a pre-existing MXCSR status bit or changes the
non-status control fields in these observations.

The negative ordinary comparison differs from Windows on **520 result-bit
cases and 576 portable-flag cases** in every tested environment/build. Of those
result differences, 512 change the numeric/NaN class and eight change the
signed-zero bit. This is independent evidence that ordinary finite-only checks
would miss a realistic substitution error. Exact NaN payload/sign comparisons
exclude the separate quiet/signaling bit; the full machine-readable comparison
retains those counts rather than folding them into a single equality result.

All eight environment/build combinations contain 16,000 rows with the complete
mode, seed, pair and variant axes. O0 and O2 produce zero record differences in
each environment. Every identity-control call preserves operand bits and flags;
each build includes 6,400 such calls. Across the five variants there are no
observed errno changes, lost seeded fenv flags, rounding-mode changes, or Windows
last-error changes where that slot exists. These are measured environment/state
observations, not a concurrent or guest-execution qualification.

### Hosted aggregation correction

The corrected capture ran the FP probes, but its Darwin job's final comparison
initially rejected equal upstream identities because a descriptive repository
path used Windows backslashes on one side and POSIX slashes on the other.
Source revision, upstream digest, fixture digests, input digest and vector
digests already agreed. The offline correction canonicalizes **only that
repository-reference separator**, records this rule, and keeps all source,
input, result and state checks exact. The original failed aggregation is not
reported as a passing hosted check. The targeted
[Darwin completion run](https://github.com/RecastIR/forge/actions/runs/47597745294)
at `3208f7dc577832e926859eddbbc4d194c8906471` subsequently passed the native
capture and corrected comparison. Its FP JSONL vectors are byte-identical to
the preceding Darwin capture at both O0 and O2. The retained Darwin projection
contains this successful completion run's full receipt. The
[capture/verification record](README.md#hosted-reference-execution) identifies
the executed probes, corrected offline comparison, and any targeted replay.

### Durable full observations

[fp_pack.py](fp_pack.py) stores repeated outcome tuples in readable dictionaries
and indexes them in a fixed, validated mode/seed/pair/variant order. It preserves
all five variants, all raw control fields and both optimization levels; identical
O0/O2 vectors share one data block. The
[Linux](fp-linux-vectors.json), [Windows](fp-windows-vectors.json),
[Darwin](fp-darwin-vectors.json) and [Wine](fp-wine-vectors.json) projections
reconstruct the original JSONL byte-for-byte, including LF versus CRLF, and
verify each original SHA-256 against its summary receipt. The unpacker rejects
a changed vector even when its reconstruction digest is recomputed but the
original receipt remains unchanged. It also validates the exact axis metadata,
line-ending enums and integer outcome indexes. Their original summary receipts
and input corpus are also exactly reconstructed. The significant observations therefore survive
the hosted artifacts' expiry without committing executables or runtime code.

## Compiler, header and dependency closure

The source revision and `src/math/fmax.c` digest remain owned by
[RTP.1's evidence](../runtime-provider-bootstrap/experiment-evidence.json) and
[pin inventory](../runtime-provider-bootstrap/upstream-pins.json). This probe
uses the original source bytes and only `-Dfmax=rtp_musl_fmax`. It does **not**
claim a stock musl libc build: native platform `math.h` defines `isnan` and
`signbit`, and their lowering is part of the qualified configuration.

The Linux GCC objects have no undefined symbols at O0 or O2. The pinned
LLVM-mingw 20240619 Windows O0 object requires `__isnan` and `__signbit`, which
the toolchain supplies at link time; O2 inlines their classification and has no
undefined object symbols. The examined Windows O2 implementation uses integer
NaN classification followed by an ordered FP comparison. Linux GCC O2 uses
`ucomisd` for NaN classification. A signaling NaN can therefore encounter
different exception-raising instructions even with identical upstream source.
The PE build and instruction inspection alone make **no Windows execution
claim**. Hosted Windows observations must identify their actual producer.

The native Windows producer's linked `isnan` and `signbit` aliases use
integer-bit classification and sign extraction. Their pinned toolchain sources
are [MinGW `math/isnan.c`][U4] and [MinGW `math/signbit.c`][U5]. The corresponding
object requirements are `__isnan` and `__signbit`; the alias spelling in a
disassembler is not an additional imported runtime API. Both files and the
installed `math.h` declare public-domain status and refer to `DISCLAIMER.PD`.
These are additional observed mathematical dependencies, not part of the
previously inventoried stateful component itself.

The executed Darwin O2 source instead uses ARM64 `fcmp` for NaN classification,
then sign handling and an ordered comparison after both NaN checks. Its
`invoke` path uses `fmov` representation transfers, a real `blr` through the
selected pointer, and a result-bit transfer. This inspected path agrees with
the executed ABI-calibration results. Neither observation is a proof about all
future Apple compiler releases or libsystem implementations.

This matters directly to RTP.2c: pinning the algorithm file is insufficient.
The build configuration must also identify classification headers/helpers,
compiler/target, FP options, optimization, the resulting dependency closure,
and the result/state regression profile. An LLVM `maxnum`, `maximum`, target
max instruction, or fast-math rewrite must not be assumed equivalent to the
identified function just because it produces the ordinary numeric maximum.
No alternate intrinsic is integrated into Forge by this investigation.

The selected no-header musl source is covered by its pinned project
[COPYRIGHT][U3]; retain its MIT copyright and permission text in source or
binary distributions containing it. This file does not create a second
provenance inventory. The compiler/header/helper portion of a shipped artifact
must be identified independently under the existing
[distribution policy](../../licensing.md#third-party-runtime-source-and-distribution)
and the prior [MinGW/toolchain closure](../runtime-component-sourcing/provenance-stateful.json).
That stateful closure is a reuse reference, not a claim that it already inventories
these newly observed mathematical helpers. This PR contains original fixtures,
reports and text observations, with no upstream implementation or runtime DLL.

## Integration decision and follow-up

**Defer production `fmax` support.** No existing Forge implementation needs to be
replaced. A candidate must first match the chosen Windows numeric/result/state
profile and have a supported guest FP argument/result boundary. EXEC must state
who owns guest FP control/status across native calls and how newly raised flags,
masked exceptions, existing flags, and error state are committed or preserved.
This is a bounded requirement for a future FP consumer, not authorization for a
general FP/SIMD context implementation in RTP.2a.

Source reuse delegates the scalar selection algorithm. Forge would still own
the ABI conversion, runtime-profile policy, NaN/zero/result adjustments if any,
FP-state effects, errno routing, source/build notices and regression coverage.
There is no measured performance or maintenance saving that justifies adding
those boundaries now. No provider implementation task follows merely from a
successful native build. RTP.2b remains independently actionable.

## Reproduction

Acquire and verify the existing pinned musl and optional LLVM-mingw inputs using
[RTP.1's explicit recipe](../runtime-provider-bootstrap/experiments.md#reproduction).
The probe itself performs no downloads and requires a fresh output directory:

```sh
python3 -B docs/research/runtime-leaf-qualification/fp_probe.py \
  --musl /absolute/path/to/verified/musl --cc gcc \
  --output build/tmp/rtp2a-fp/reproduce

ASAN_OPTIONS=detect_leaks=0 python3 -B \
  docs/research/runtime-leaf-qualification/fp_probe.py \
  --musl /absolute/path/to/verified/musl --cc gcc --sanitize \
  --output build/tmp/rtp2a-fp/reproduce-sanitize
```

On Windows, use native LLVM-mingw clang, keep the checkout/source bytes in LF
form, and supply `--objdump` to the corresponding `llvm-objdump.exe`. On Darwin
ARM64, use the selected native clang and `llvm-objdump`. `--cross-windows` with
the Linux LLVM-mingw compiler builds and inspects PE artifacts without executing
them. `--expected-source-sha` enforces a hosted producing revision. Output includes
the corpus, exact JSONL vectors, command transcripts and a summary. Do not commit
the generated executable, object or imported runtime bytes.

For already captured data:

```sh
python3 -B docs/research/runtime-leaf-qualification/fp_compare.py \
  --windows /absolute/path/to/windows-artifact/fp \
  --candidate /absolute/path/to/darwin-artifact/fp \
  --output build/tmp/rtp2a-fp/windows-darwin-comparison.json
```

To replay the complete comparison from committed observations after artifacts
expire, use fresh output directories:

```sh
for profile_name in windows darwin wine linux; do
  python3 -B docs/research/runtime-leaf-qualification/fp_pack.py unpack \
    --input "docs/research/runtime-leaf-qualification/fp-${profile_name}-vectors.json" \
    --output "build/tmp/rtp2a-fp/retained-${profile_name}"
done
python3 -B docs/research/runtime-leaf-qualification/fp_compare.py \
  --windows build/tmp/rtp2a-fp/retained-windows \
  --candidate build/tmp/rtp2a-fp/retained-windows \
  --candidate build/tmp/rtp2a-fp/retained-darwin \
  --candidate build/tmp/rtp2a-fp/retained-wine \
  --candidate build/tmp/rtp2a-fp/retained-linux \
  --output build/tmp/rtp2a-fp/retained-comparison.json
```

## Memory and Resource Safety

The process owns the input file, fixed-size pattern array, modules and output
stream. Every operation receives scalar values; neither source nor runtime
candidate receives a guest address or retains an input pointer. `invoke` borrows
the function pointer only for its synchronous call. The loaded module remains
owned until all observations finish and is released on normal completion;
early process termination releases its OS resources. The harness saves its
original fenv, resets a controlled masked environment before each call and
restores the original on normal exit. Error exits terminate this disposable
process and do not publish results into a guest.

The sanitizer covers the original harness and compiled source, not system
`libm`, Microsoft CRT internals, translated execution, guest exception delivery,
or concurrent calls. There are no guest mappings, native guest-memory borrows,
heap ownership transfers or retained callbacks in this experiment. Those absent
paths are not covered merely by the host harness passing.

[U1]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/fmax-fmaxf-fmaxl?view=msvc-170
[U2]: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170
[U3]: https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/COPYRIGHT
[U4]: https://github.com/mingw-w64/mingw-w64/blob/7c9cfe6708cafc83c14a2654308b2db62b126eae/mingw-w64-crt/math/isnan.c
[U5]: https://github.com/mingw-w64/mingw-w64/blob/7c9cfe6708cafc83c14a2654308b2db62b126eae/mingw-w64-crt/math/signbit.c
[U6]: https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf
