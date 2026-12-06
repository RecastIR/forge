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

Use `--cc clang` on Darwin; the [hosted recipe](darwin-ci-steps.yml) uses the actual
Xcode compiler and the existing Forge Dev runner. For the pinned experimental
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

The temporary workflow and Darwin steps are removed from `.github` after their
immutable receipts are captured. Recipes remain here for deliberate replay;
this does not create a new permanent CI gate or a fourth ordinary macOS runner.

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

The current source and original/adapted Linux probes, clean replays, composition
controls and original PE identity have been exercised. Dedicated Windows, Wine
and Darwin receipts and final hosted CI are captured during publication and
indexed here before the PR is marked ready. Passing ordinary CI alone does not
establish any new stateful qualification result.

All generated upstream copies, binaries, native output and full command logs
stay below `build/tmp`. The PR contains reports, original fixtures/reproducers,
the explicit minimal source patch, textual receipts and documentation links.
