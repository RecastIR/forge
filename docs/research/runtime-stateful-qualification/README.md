# RTP.2b reproduction and verification

Start with [the report](../runtime-stateful-qualification.md). The original
candidate, upstream pins and incorporated closure remain authoritative in
[RTP.1a provenance](../runtime-component-sourcing/provenance-stateful.json).
These are opt-in research probes; ordinary Forge builds/tests download nothing
and do not run them automatically.

## Native source qualification

Acquire clean explicit inputs using the existing pinned-source recipe:

```sh
git clone --depth 1 --branch v12.0.0 https://github.com/mingw-w64/mingw-w64.git build/tmp/rtp2b-inputs/v12
git clone --depth 1 --branch v13.0.0 https://github.com/mingw-w64/mingw-w64.git build/tmp/rtp2b-inputs/v13
python3 -B docs/research/runtime-stateful-qualification/native-probe.py \
  --mingw build/tmp/rtp2b-inputs/v12 --update-mingw build/tmp/rtp2b-inputs/v13 \
  --cc gcc --output build/tmp/rtp2b-native-1
python3 -B docs/research/runtime-stateful-qualification/native-probe.py \
  --mingw build/tmp/rtp2b-inputs/v12 --update-mingw build/tmp/rtp2b-inputs/v13 \
  --cc gcc --output build/tmp/rtp2b-native-2
python3 -B docs/research/runtime-stateful-qualification/source-record.py \
  build/tmp/rtp2b-native-1 --replay build/tmp/rtp2b-native-2 \
  > build/tmp/rtp2b-native-record.json
```

The script verifies the pinned commits and clean trees, applies the minimal
patch with zero fuzz into disposable copies, and tests both source variants at
O0/O2/O3. It checks lifecycle/resource observations, forced-moving allocation,
initial/growth failures, reentry and distinct owners. It executes actual adapted
growth rejection with reduced test limits and independent arithmetic models for
32/64-bit width. Mutations stay in the output directory. Every subprocess and
failure diagnostic is retained in `commands.json`; the durable compact record
retains common observations, their digests, producer hashes and failed attempts.

On Darwin use `--cc "$(xcrun -f clang)" --cc-arg=-isysroot
--cc-arg="$(xcrun --show-sdk-path)"`; the [hosted recipe](darwin-ci-steps.yml)
records the actual Xcode compiler/SDK and reuses the existing Forge Dev runner.
For the pinned experimental
LLVM-mingw Clang on Linux, select its `bin/clang` and
`--cc-arg=--target=x86_64-linux-gnu`. The archive digest and acquisition command
are already in [RTP.1](../runtime-provider-bootstrap/experiments.md#reproduction).
That package does not supply Linux ASan runtime archives; its recorded linkage
failures do not count as sanitizer passes.

Leak-enabled and leak-disabled sanitizer attempts are separate. Original-source
function-type violations may trap where the compiler supports that sanitizer.
A recorded expected source defect or unsupported sanitizer is not silently
changed into success. Consult [source safety](source-safety.md),
[GCC results](native-linux-gcc.json) and [Clang results](native-linux-clang.json).
The [Darwin receipt](native-darwin.json) preserves its missed function-type
negative control and unsupported leak detection separately from successful
ordinary execution.

## Original PE identity and existing Forge admission

Use the already acquired, digest-verified LLVM-mingw 20240619 UCRT Linux package:

```sh
python3 -B docs/research/runtime-stateful-qualification/pe-probe.py \
  --mingw build/tmp/rtp2b-inputs/v12 \
  --toolchain /absolute/path/to/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64 \
  --output build/tmp/rtp2b-pe-1
```

The probe verifies the authoritative header/import digests, builds only the
selected component and compares the DLL digest with RTP.1a. Repeat using another
empty directory for a clean replay. It records compilation, imports/exports,
unwind/TLS/entry facts and artifact identity without executing the Windows DLL.

On a provisioned Darwin host, a separately identified original-declaration-shim
build exercises current Forge admission:

```sh
python3 -B docs/research/runtime-stateful-qualification/pe-probe.py \
  --mingw build/tmp/rtp2b-inputs/v12 --llvm-bin /absolute/path/to/llvm/bin \
  --forge build/dev/forge --output build/tmp/rtp2b-darwin-pe
```

That route uses a generated five-symbol import description and records a new
artifact identity. It is not the original toolchain/header closure. The probe
attempts `forge inspect` and function lifts at all three actual export RVAs;
the existing DLL-admission barrier must reject publication. No DLL flag is
patched, no single-image disguise is used and no admission check is disabled.
Native linkage/execution remain unrun after a blocked translation.

## Independent Windows and Wine references

[reference-fixture.c](reference-fixture.c) uses SDK-declared opaque storage and
typed callbacks. [reference.py](reference.py) records OS/runtime/module/export,
producer/header/fixture and observation identities. Each of two compiler
optimization variants and two request routes runs eight primary cases and six
characterizations in fresh child processes: 56 runs per available backend.
The runner retains failed/partial receipts, checks baseline/optimized equality
and never changes expectations to force Wine/Windows agreement.

On Windows, activate a Visual Studio x64 developer environment and run:

```powershell
python -B docs/research/runtime-stateful-qualification/reference.py `
  --expected-source-sha (git rev-parse HEAD) `
  --output "$env:TEMP/rtp2b-reference-unique/reference.json"
```

Use a fresh output parent for each capture. It builds original `/MT` reference
fixtures with `/Od` and `/O2`, dynamically calls the selected system runtime and
records the actual function-owning module. No table members are inspected and
no Microsoft allocation failure is injected.

The [Windows/Wine workflow recipe](windows-reference-workflow.yml) reuses
Windows Server 2022 and the repository's pinned Debian/Wine 8 Dockerfile. Wine
uses a host-verified source manifest because the reference image has no Git.
The runner verifies every manifest input digest; `source_sha_origin` records
that boundary. The container runs with no network, dropped capabilities and no
new privileges. Binaries and runtime DLLs are excluded from uploaded evidence.

The recipes reproduce the experiment, while the receipts identify the exact
observed environment. Hosted `windows-2022` and macOS labels may later supply
different images, compiler patches or system runtimes. Compare their recorded
versions and hashes before claiming an exact replay. A different runtime or
compiler is a new qualification record, not a reason to overwrite this baseline.
Re-executing the exact historical Windows binary requires an appropriately
supplied installation with the recorded identity; this PR supplies no runtime
binary or distribution permission.

The independent full replays are retained separately in
[windows-reference-replay.json](windows-reference-replay.json) and
[wine-reference-replay.json](wine-reference-replay.json). They came from
[run 47599468026](https://github.com/RecastIR/forge/actions/runs/47599468026) at
`f48315c33ba0a0eb7814673743b9250df59ffc67`, with the same fixture/runner inputs.
All 56 child records per backend, producer/artifact identities and runtime bytes
are identical to the primary captures. Windows environment metadata is identical;
Wine's hosted kernel and rebuilt container image ID changed and remain recorded.
This is full observation/artifact replay, not a claim that the entire Wine host
environment is bit-identical.

The temporary workflow and Darwin steps are removed from `.github` after their
immutable receipts are captured. Recipes remain here for deliberate replay;
this does not create a new permanent CI gate or a fourth ordinary macOS runner.

## Exact native/reference comparison

The matched native adapter extracts the returning case body verbatim from
`reference-fixture.c`. Its receipt records the whole fixture and extracted-slice
hashes. It uses the broad source harness's allocation/lock ledger without
reimplementing the case logic. It also runs a leak-free lost-registration mutant
whose resource counters all balance while its callback trace differs.

```sh
python3 -B docs/research/runtime-stateful-qualification/native-reference-probe.py \
  --mingw build/tmp/rtp2b-inputs/v12 --cc gcc \
  --output build/tmp/rtp2b-matched-1
python3 -B docs/research/runtime-stateful-qualification/native-reference-probe.py \
  --mingw build/tmp/rtp2b-inputs/v12 --cc gcc \
  --output build/tmp/rtp2b-matched-2 \
  --replay build/tmp/rtp2b-matched-1/results.json
python3 -B docs/research/runtime-stateful-qualification/compare-references.py \
  --windows docs/research/runtime-stateful-qualification/windows-reference.json \
  --wine docs/research/runtime-stateful-qualification/wine-reference.json \
  --native build/tmp/rtp2b-matched-2/results.json \
  --output build/tmp/rtp2b-comparison/reference-comparison.json
```

The [stored native receipt](native-reference-results.json) verifies all four
original/adapted O0/O2 configurations, thirteen returning cases and two clean
build directories. The [stored comparison](reference-comparison.json) includes
every comparison detail and input hash. Windows/Wine comparisons retain exact
error fields, stdout semantic events, stderr and child status. Native comparison
excludes only the declared Windows error fields and the actual process-terminal
case; it preserves all callback phases, API returns and completion observations.

## Composition controls

```sh
python3 -B docs/research/runtime-stateful-qualification/composition-validator.py \
  > build/tmp/rtp2b-composition.json
```

The [receipt](composition-results.json) includes three accepted model compositions
and eleven rejected ones. It tests explicitly declared metadata and capabilities,
with no memory access or callback invocation. It does not implement or exercise
a production provider resolver. Hypothetical capabilities in accepted inputs
are labeled separately from current Forge support.

## Verification status

| Stage | Measured result and evidence |
| --- | --- |
| Source acquisition and audit | Exact clean v12/v13 pins; original and adapted bodies match across the two revisions. Audited Forge main remains `fe170b53061a9e11847d7a3ac0a47d42e629b26b`. [Audit](current-source-audit.json), [source safety](source-safety.md) |
| Native Linux compilation/execution | GCC 14.2 and Clang 18.1.8 each run twelve ordinary builds with eighteen observations, two reduced-limit branches and seven mutation controls. Clean replays reproduce ordinary observations and object/executable hashes. [GCC](native-linux-gcc.json), [Clang](native-linux-clang.json) |
| Native Darwin compilation/execution | macOS 26.7.2 ARM64 / Apple Clang 21: two clean runs each complete twelve ordinary builds, two finite guard cases and seven mutants. Observations/provider objects match; executable hashes differ. Leak-enabled sanitizer is unsupported and the original function-type control is not detected. [Receipt](native-darwin.json), [source analysis](source-safety.md#final-darwin-arm64-source-execution) |
| Native matched reference corpus | Four builds × thirteen returning cases; clean replay plus a leak-free registration-loss control. [Receipt](native-reference-results.json) |
| Original PE rebuild/inspection | Reproduces RTP.1a's 2,560-byte DLL digest, three exports, five imports, two unwind entries, absent TLS/automatic entry. Full actual preprocessor dependency set checked against the historical closure; two clean rebuilds agree. [Receipt](pe-original.json) |
| Darwin Forge translation/admission | Distinct LLVM/research-shim PE compiles and inspects. All three exported roots fail existing DLL admission with `ENTRY_DLL`, exit 1 and no IR. Native linkage and guest execution remain unrun. [Receipt](pe-darwin.json), [actual checkout/tool identities](darwin-context.json) |
| Windows selected-contract execution | Actual Microsoft UCRT: 56 children, 44 normal completions (32 primary), eight abnormal same-table nested characterizations, four expected process exits. O0/O2 observations agree. [Receipt](windows-reference.json) |
| Wine selected-contract execution | Actual Wine UCRT: 56 children, 52 normal completions and four expected process exits. O0/O2 observations agree. [Receipt](wine-reference.json) |
| Candidate DLL on Windows/Wine | Not executed by these probes; selected-contract references and native source execution are independently identified. The PE receipt makes no runtime-execution claim. |
| Semantic comparison | Windows/Wine: 32/32 primary and 12/24 characterization matches; three named reentry cases differ. Windows/native: 32/32 primary and 8/20 returning-characterization matches. Wine/native: all 52 projected returning comparisons agree. [Computed comparison](reference-comparison.json) |
| Composition rejection | Three positive models and eleven negative compositions pass their declared validators. This is not a production resolver. [Receipt](composition-results.json) |
| Local ordinary checks | `make format-check`, `make lint`, and `make test CONFIG=Debug` attempted and blocked by missing CMake/provisioned presets. No blocked command counts as a pass. [Command receipts](local-verification.json) |

The complete Windows/Wine references were produced by source commit
`8a91898f8aa9d21b978fc384895e096d82fcf1af` in
[run 47597969371](https://github.com/RecastIR/forge/actions/runs/47597969371).
[Contract results](reference-contract.md#final-measured-reference-results)
record exact runtime, compiler, SDK, export and artifact identities. Windows
checkout bytes use CRLF, while Wine/native inputs use LF; the recorded producer
hashes remain exact and are verified against those distinct byte forms.

Two earlier Windows capture attempts remain explicit evidence. [Attempt
1](windows-attempt-1.json) stopped at compilation because MSVC `/W4 /WX` rejected
a constant `sizeof` condition; the fixture now expresses the same ABI assumptions
as compile-time assertions. [Attempt 2](windows-attempt-2.json) stopped after the
first same-table characterization access violation. The final runner preserves
that abnormal outcome and continues with the next isolated child. It still
rejects failed primary cases, missing identities and incomplete zero-exit runs;
no primary conformance expectation was weakened.

The [first Darwin attempt](darwin-attempt-1.json) compiled the original provider
body at O0, then failed to compile the host harness because `assert.h` was absent
from the direct compiler invocation's search path. The corrected research recipe
passes `-isysroot` using the installed SDK reported by `xcrun --show-sdk-path`,
through the producer's existing `--cc-arg` option. It changes neither the provider
body nor a test assertion. This first attempt executed no provider callbacks and
reached neither sanitizer execution nor the PE/admission probe.

The [second Darwin attempt](darwin-attempt-2.json) completed twelve ordinary
source builds/executions and both lowered arithmetic-limit branches. ASan/UBSan
completed with leak detection disabled; enabling it aborted before the corpus
with the explicit diagnostic that leak detection is unsupported on this platform.
Apple Clang accepted the function-type trap flags but ran the original invalid
call without trapping. The first recorder had assumed this negative control
would trap everywhere and stopped at that expectation. The corrected recorder
retains `expected source defect not detected` and `expectation_met: false`, then
continues independent experiments. Adapted normal execution remains mandatory.
This is a detector limitation with an unproven internal cause, not a source-safety
pass or a weakened production gate.

The [completed Darwin capture](darwin-capture.json) comes from
[run 47600736964, job 145928904784](https://github.com/RecastIR/forge/actions/runs/47600736964/job/145928904784)
at producing PR head `8ffda98dc8715ab0584240111007908d02b2ab48`. Its actual CI
merge checkout is `d109ed731f01e4ac514765c4003fc4db48917045`; the separate
[context](darwin-context.json) preserves both identities. Each of two clean
native runs records 84 commands, with twelve ordinary builds, two guard cases,
four ASan/UBSan attempts, original/adapted function-type attempts and seven
mutants. Source/configuration and ordinary provider objects reproduce, as do
all ordinary observations, sanitizer statuses and mutant detections. Native
executables do not reproduce byte-for-byte. The cause remains unproven; no
unrecorded linker explanation or second-run digest is inferred. Only JSON
evidence was uploaded, so this receipt does not supply executables for further
binary comparison. The PE/Forge probe then completed through the existing
`ENTRY_DLL` admission rejection for all three roots. It attempted no guest
callback, native linkage, multi-image execution or admission bypass.

GCC's ASan/UBSan observations with `detect_leaks=0` pass. Its leak-enabled attempts
fail with an unresolved LeakSanitizer fatal diagnostic; zero ledger allocations
are not a substitute. The LLVM-mingw package lacks Linux ASan runtime archives,
so those Clang links are blocked. Clang's separate function-type trap detects the
original call and completes with the typed adaptation. Consult each platform's
receipt for the actually instrumented provider and harness paths.

The record verifier is an offline integrity/replay check. It verifies historical
audit files at their recorded commit, current producer hashes, exact compact
receipt hydration, source observation hashes, composition results and computed
comparison output. It does not rebuild omitted proprietary runtimes or claim to
re-execute Windows from a Linux host.

```sh
python3 -B docs/research/runtime-stateful-qualification/verify-records.py \
  --output build/tmp/rtp2b-record-checks/results.json
```

Use a fresh output path. The historical producing commits must be present in the
local Git object database; a shallow checkout may need an explicit fetch. Add
`--mingw /absolute/path/to/pinned-v12` to verify the already acquired additional
contract-source files. The verifier never fetches missing inputs implicitly.

The retained [offline verification receipt](verification.json) records the
final integrity and deterministic replay checks, including the optional acquired
source input. Passing those checks means the evidence is internally consistent;
it does not turn a blocked stage, missed negative control or unsupported
sanitizer into a successful qualification result.

All generated upstream copies, binaries, native output and full command logs
stay below `build/tmp`. The PR contains reports, original fixtures/reproducers,
the explicit minimal source patch, textual receipts and documentation links.
Ordinary hosted CI is separately reported at the final PR head and does not
repeat these opt-in qualification experiments automatically.
