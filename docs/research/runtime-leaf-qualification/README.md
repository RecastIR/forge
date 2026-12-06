# RTP.2a evidence and reproduction

The [main report](../runtime-leaf-qualification.md) owns the qualification
contracts and decisions. This directory contains original, opt-in experiments,
text observations and reproducible comparisons. It contains no upstream source,
generated executable, proprietary runtime file or production provider.

The audited production revision is
`fe170b53061a9e11847d7a3ac0a47d42e629b26b`. Later research commits identify the
producers. Individual fixture and production-source hashes are also checked:
a locally captured Git HEAD alone does not identify uncommitted research edits.
The [source audit](source-audit.json), existing
[RTP.1a provenance](../runtime-component-sourcing/provenance-leaf.json) and
[RTP.1 source evidence](../runtime-provider-bootstrap/experiment-evidence.json)
are the authorities, not a new provider inventory.

## Evidence map

| Evidence | What it establishes |
| --- | --- |
| [Source audit](source-audit.md), [hash ledger](source-audit.json) | Implemented memory, ABI, execution and licensing boundaries at audited main; local runtime CTest and failed GCC sanitizer attempt. |
| [String findings](strcmp-findings.md) | Return, access, error-state and integration assessment, including the independently compiled EXE. |
| [Linux strings](strcmp-linux.json), [Darwin strings](strcmp-darwin.json) | Native source/library corpus replay, child-isolated guard outcomes, exact compiler and artifact identities, source-harness sanitizer coverage. |
| [Windows strings](strcmp-windows.json), [Wine strings](strcmp-wine.json) | Fresh native Windows reference and separate execution of the same PE under pinned Wine; invalid-domain faults stay distinct. |
| [Linux actual runtime](forge-linux-evidence.json), [Darwin actual runtime](forge-darwin-evidence.json), [instrumented Darwin runtime](forge-darwin-sanitize-evidence.json) | Real unchanged checked service in a managed invocation; complete corpus and fourteen standalone checked-memory cases at O0/O2. |
| [Windows guest fixture](guest-windows.json), [Darwin guest stages](guest-darwin.json) | Windows PE execution, actual Forge lifting/publication/execution for O0, and O2 rejection without publication. |
| [Prefixed NOP follow-up](#prefixed-nop-follow-up) | After the NOP admission fix, the same O0/O2 PEs execute freshly on Windows and through Forge on Darwin ARM64. |
| [FP findings](fp-findings.md), [Windows comparison](fp-windows-comparison.json) | Selected UCRT contract, exact result/state comparisons and compiler/helper closure. |
| [Linux](fp-linux-vectors.json), [Windows](fp-windows-vectors.json), [Darwin](fp-darwin-vectors.json), [Wine](fp-wine-vectors.json) FP dictionaries | Lossless complete result vectors, including all five variants, calibration controls and original receipt bytes. |
| [Hosted evidence ledger](hosted-evidence.json) | Capture commits, workflow/job/artifact identities, unsuccessful attempts, retained file digests and exact execution stages. |
| [Evidence validator](validate_evidence.py) | Offline historical integrity, current applicability and corruption negative controls without upstream downloads. [Method](../evidence-revisions.md) |

The raw Unix guard records are retained as `strcmp-{linux,darwin}-guards-O0.jsonl`
and `-O2.jsonl`. Their hashes are checked against the corresponding receipts.
Windows/Wine guard observations are inline in their receipts. Generated binary
result vectors for strings are represented by full digests and independently
reconstructable corpus/results, as in RTP.1a; binary build output stays outside
the PR. The FP dictionary format preserves all captured records byte for byte.

## Prerequisites and input acquisition

Every reproducer requires a **new disposable output directory** beneath
`build/tmp` or the hosted runner's temporary directory. A stale nonempty directory
is not accepted as a result. These scripts do not download dependencies.

Acquire musl and the selected toolchain explicitly using the existing
[RTP.1a instructions](../runtime-component-sourcing/README.md) and pins.
The musl checkout must be revision
`0784374d561435f7c787a555aeab8ede699ed298`; the scripts verify the actual selected
file bytes against existing authoritative provenance. Do not silently refresh
the checkout or substitute an optimized architecture-specific implementation.

The recorded Windows producer is LLVM-mingw `20240619`, Clang 18.1.8. Its native
Windows archive is
[`llvm-mingw-20240619-ucrt-x86_64.zip`](https://github.com/mstorsjo/llvm-mingw/releases/download/20240619/llvm-mingw-20240619-ucrt-x86_64.zip),
SHA-256 `810703594a7e3eea03385b5329c7ea3bd65f5e496b44cf1b68c17ff436d265e7`.
This is a Windows-host archive of the previously selected producer revision,
not the differently hashed Linux-host archive. The Linux cross producer and
its archive digest remain in RTP.1a. Copy the applicable musl and bundled
LLVM/MinGW notices alongside any research binaries that are distributed.

The full captured commands, build flags, SDK selections, runtime module paths,
symbol offsets and binary/source hashes are in the receipts and hosted ledger.
Producers use runtime-supplied data, `-fno-builtin`, no LTO and no fast math.
Source objects and runtime function-pointer paths remain separately inspectable.

## Native string and checked-service reproduction

Run from the repository root, with a host C compiler, C++20 compiler, CMake and
an appropriate disassembler already installed:

```sh
RTP2A_MUSL=/absolute/path/to/pinned/musl
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
python3 -B docs/research/runtime-leaf-qualification/strcmp_probe.py \
  --musl "$RTP2A_MUSL" --cc gcc --objdump objdump \
  --output build/tmp/rtp2a-strings-replay --sanitize
python3 -B docs/research/runtime-leaf-qualification/forge_probe.py \
  --cxx c++ --cmake cmake --output build/tmp/rtp2a-forge-replay
```

On Darwin ARM64 use `--cc "$(xcrun --find clang)"`,
`--objdump "$(xcrun --find llvm-objdump)"` and
`--cxx "$(xcrun --find clang++)"`. The scripts record the SDK queried through
`xcrun` and pass it explicitly to direct compiler commands and CMake. The
host-qualified Forge setup is the existing
[native setup action](../../../.github/actions/native-setup/action.yml); it is
not a new host profile. The recorded Darwin sanitizer capture leaves
`ASAN_OPTIONS` and `UBSAN_OPTIONS` unset, as its receipt and exact recipe record.

The string producer first validates the original RTP.1a Windows receipt,
producer-script LF/CRLF identity, complete input digest and complete Windows
result digest. It then runs the scalar, normalized, native-library and deliberately
staged variants. An explicitly supplied failing disassembler is a failure,
not a successful inspection. Only source/adapter instructions are claimed as
inspected when host-library/shared-cache instructions are unavailable.

The checked-service producer builds the canonical `FORGE_RUNTIME_ONLY` target
at O0/O2, links the original harness and invokes the actual unchanged service.
Its fourteen boundary cases use standalone checked APIs, not generated
terminal-fault propagation. To instrument the runtime and harness on a supported
compiler, use a separate directory and append `--sanitize`.

The recorded Linux GCC runtime sanitizer attempt failed at compile time in
unchanged critical-section code; it is not a passing sanitizer run. Source-only
Linux ASan/UBSan results used `ASAN_OPTIONS=detect_leaks=0` after a retained
LeakSanitizer environment failure. Darwin's separate runtime sanitizer receipts
record successful instrumentation and execution; host libc internals remain
outside either instrumentation scope.

The broader runtime-only tests use the existing target names:

```sh
cmake -S . -B build/tmp/rtp2a-forge-replay/O0/build -DBUILD_TESTING=ON
cmake --build build/tmp/rtp2a-forge-replay/O0/build --parallel 2
ctest --test-dir build/tmp/rtp2a-forge-replay/O0/build --output-on-failure
```

## Windows reference reproduction

Run the following on actual 64-bit Windows after explicit input acquisition.
Keep source checkout line endings fixed (`git config core.autocrlf false` before
checkout) and retain the DLL identities of that run; another Windows update
does not automatically reproduce this runtime profile.

```powershell
$RTP2A_MUSL = 'C:/research/musl'
$RTP2A_TOOLCHAIN = 'C:/research/llvm-mingw-20240619-ucrt-x86_64'
$RTP2A_HEAD = git rev-parse HEAD
python -B docs/research/runtime-leaf-qualification/windows_probe.py `
  --musl $RTP2A_MUSL --cc "$RTP2A_TOOLCHAIN/bin/x86_64-w64-mingw32-clang.exe" `
  --expected-source-sha $RTP2A_HEAD --output build/tmp/rtp2a-windows/strcmp
python -B docs/research/runtime-leaf-qualification/fp_probe.py `
  --musl $RTP2A_MUSL --cc "$RTP2A_TOOLCHAIN/bin/x86_64-w64-mingw32-clang.exe" `
  --objdump "$RTP2A_TOOLCHAIN/bin/llvm-objdump.exe" `
  --expected-source-sha $RTP2A_HEAD --output build/tmp/rtp2a-windows/fp
python -B docs/research/runtime-leaf-qualification/guest_probe.py build `
  --musl $RTP2A_MUSL --toolchain $RTP2A_TOOLCHAIN `
  --output build/tmp/rtp2a-windows/guest
```

The string helper isolates each deliberate invalid input in a child process.
The producer checks both Python's loaded System32 module and each child's
actual module/export RVA, then checks the runtime digest again after execution.
It preserves unsigned exception termination `0xc0000005`, return values and
separate harness/legacy-CRT errno/last-error sentinels. Invalid strings are
characterization of this implementation, not universal C compatibility rules.

The FP helper loads `ucrtbase.dll!fmax` and `_errno` from the identified module,
records the resolved owner and checks legacy MSVCRT export availability. The
captured legacy runtime has no `fmax` export. Float bits cross the C ABI without
Python floating conversion; identity controls exercise the same transfer.

## Durable FP vectors

The five variants are runtime, pinned source, ordinary-max negative control,
left identity and right identity. Each build has 20 × 20 ordered input pairs,
four rounding modes, two flag seeds and five variants: **16,000 records plus
one identity row**. No row is dropped because two results compare numerically
equal. Result bits, portable flags, raw control/status, errno and last error
remain distinct fields.

`fp_pack.py` dictionary-codes repeated complete observation tuples and shares
identical O0/O2 vectors. Its output is ordinary readable JSON. `unpack` recreates
the original JSONL line endings, field order and complete original receipt,
then requires exact original SHA-256 equality. It also reconstructs the fixed
input corpus only after its digest equals the captured identity. This makes
the evidence independent of expiring hosted artifacts.

```sh
for rtp2a_platform in linux windows darwin wine; do
  python3 -B docs/research/runtime-leaf-qualification/fp_pack.py unpack \
    --input "docs/research/runtime-leaf-qualification/fp-${rtp2a_platform}-vectors.json" \
    --output "build/tmp/rtp2a-durable-${rtp2a_platform}"
done
python3 -B docs/research/runtime-leaf-qualification/fp_compare.py \
  --windows build/tmp/rtp2a-durable-windows \
  --candidate build/tmp/rtp2a-durable-windows \
  --candidate build/tmp/rtp2a-durable-darwin \
  --candidate build/tmp/rtp2a-durable-wine \
  --candidate build/tmp/rtp2a-durable-linux \
  --output build/tmp/rtp2a-durable-comparison.json
```

The comparator canonicalizes **only** slash direction in the descriptive
repository provenance-record path. Source revision/digest, fixture bytes,
patterns, corpus and result-vector hashes still require exact equality. No
result, exception, payload or runtime difference is normalized away.
MXCSR comparisons use changes from each captured call baseline, separating
harness seeding differences from effects of `fmax`. ARM64 has no x86 MXCSR
equivalence claim. See [FP findings](fp-findings.md) for omitted trap/flush/x87
coverage and the precise compiler/helper dependency closure.

For a fresh host-owned capture use `fp_probe.py --musl ... --cc ... --objdump ...
--output ...`; on a non-Windows host, `--cross-windows` explicitly stops after
PE construction/inspection. It is not Windows execution.

## Guest body reproduction

The Windows `guest_probe.py build` command above creates ordinary independent
EXEs. Transfer that directory, including its complete receipt, to the supported
Darwin ARM64 host. Build the existing Forge targets through the documented
provisioned `dev` preset, then run:

```sh
cmake --preset dev
cmake --build --preset dev --target forge forge_runtime forge_startup --parallel 3
python3 -B docs/research/runtime-leaf-qualification/guest_probe.py forge \
  --forge build/dev/forge --windows /absolute/path/to/windows/guest \
  --output build/tmp/rtp2a-guest-replay
```

The consumer rejects incomplete/empty Windows receipts, missing O0/O2 rows,
producer/fixture/source/binary identity differences, non-Windows reference
stages or unexpected reference exits. Each Forge stage records compiler exit,
diagnostic, publication and any native execution separately. In this capture
O0 executes with exit 42; O2 is rejected on `LIFT_UNSUPPORTED_PREFIX` and publishes
no executable. The script's completed experiment status does not mean that
every candidate executed. No provider DLL is relabeled or admitted.

## Hosted reference execution

The [Windows/Wine capture recipe](reference-workflow-windows-wine.yml) is the
exact temporary workflow used at
`4f9a4838dce24fb40eddad5dd710de7f9a42a9dc`,
[run 47597271948](https://github.com/RecastIR/forge/actions/runs/47597271948).
Windows and Wine succeeded. Darwin executed all native/source/runtime/guest
probes, but its final offline aggregation failed on descriptive path separators;
its upload also omitted the full `forge-evidence.json` receipts. Neither defect
is hidden as a green workflow.

The targeted [Darwin completion recipe](reference-workflow-darwin.yml) reuses
that exact Windows artifact and records the full Darwin text receipts. It does
not recapture or replace the Windows reference. All its steps passed in
[run 47597745294](https://github.com/RecastIR/forge/actions/runs/47597745294),
produced from `3208f7dc577832e926859eddbbc4d194c8906471`. The
[hosted ledger](hosted-evidence.json) records the producing commit, final run,
job conclusions, artifact ZIP digests and retained text-file identities.

The earlier exploratory run is also recorded: missing explicit macOS SDK
selection prevented standalone native compilation; Wine's wrapper returned
zero while printing a debugger page-fault diagnostic that the first parser
did not classify. The corrected parser preserves that diagnostic, wrapper exit
and unavailable guest exception code separately. It does not reinterpret a
Wine debugger outcome as a normal return or a measured Windows exception code.

Wine uses the repository's existing pinned reference image, provisioned by
`make provision-fixtures`, then executed with no network, dropped capabilities
and read-only input/repository mounts. `wine_probe.py` receives the actual image
ID through `RTP2A_WINE_IMAGE_ID`; its receipt records Wine 8.0, module hashes and
loader limitations. The recipe contains the exact existing-container command.
Agreement with Wine is not a Windows compatibility result.

The temporary workflow is removed from `.github/workflows` in the final PR.
These recipes are dormant research files and do not add a fourth ordinary
macOS allocation, implicit dependency download or default qualification gate.
Re-enabling a recipe is an explicit opt-in reference capture and should bind the
chosen Windows artifact and producer revision afresh.

## Prefixed NOP follow-up

The O2 rejection recorded above was LLVM's ten-byte alignment padding
`66 2E 0F 1F 84 00 00 00 00 00` at RVA `0x1056`. Forge now admits that NOP form
(`66 2E 0F 1F /0`) and no other spelling. Its operand is not a data access.
[Admitted contract and excluded neighbours](../../lifting.md#supported-x86-64-forms)
· [Function and leaf regressions](../../../tests/integration/test_functions.py)
· [Executable regression](../../../tests/fixtures/executable-prefixed-nop.s)
· [Differential leaf](../../../tests/differential/fixtures/control_flow/cfg_cases.S)

The historical receipts above are unchanged. The follow-up observations are kept
separately under [`prefixed-nop/`](prefixed-nop/capture.json). The
[recipe](reference-workflow-prefixed-nop.yml) ran the unchanged `guest_probe.py`
in run [47656620765](https://github.com/RecastIR/forge/actions/runs/47656620765).
The Windows build used the same pinned musl and LLVM-mingw inputs, and both PEs
matched the retained digests exactly (`bf677f70…` and `7ac5d691…`). Windows
Server 2022 returned 42 for each. Forge at `f7ec588` published both PEs on
macOS 26.7.2 ARM64, and both translations exited 42 with empty streams.

`guest_probe.py` reports `completed` even when lifting fails, so that status is
not evidence of success. The strict check requires the retained PE identity,
compiler exit 0, publication, native exit 42 and empty streams for both levels:

```sh
python3 -B docs/research/runtime-leaf-qualification/check_guest_success.py \
  windows docs/research/runtime-leaf-qualification/prefixed-nop/guest-windows.json
python3 -B docs/research/runtime-leaf-qualification/check_guest_success.py \
  darwin docs/research/runtime-leaf-qualification/prefixed-nop/guest-darwin.json
```

Applied to the historical [Darwin receipt](guest-darwin.json), the check fails
on O2. This result covers an independent single-image EXE only. It does not
qualify a runtime provider.

## Verification

The [hosted ledger](hosted-evidence.json) and [source audit](source-audit.json)
record exact commands, environment identities, successes and unsuccessful
attempts. New qualification coverage is separate from ordinary Forge CI:

- Complete 65,590-case retained corpus replay at O0/O2, native and actual-service
  execution, deliberate invalid-input fault cases and error-state sentinels.
- 435 guard observations per native build; 160 per Windows build; pinned Wine
  corresponding observations with its own wrapper/exception classification.
- 3,200 FP calls per variant/build and all five variants, with exact-bit/state
  comparison and ABI-transfer calibration; all durable vectors round-trip.
- Actual Forge independent guest-body O0 execution; O2 rejection and nonpublication.
- ASan/UBSan of the original source/harness on Linux and Darwin, and all real
  runtime translation units plus checked-service harness on Darwin. Host runtime
  internals, deliberately faulting guard children and guest FP state are not
  claimed as sanitizer coverage.
- Runtime-only CTest: all four existing tests passed locally. Local full
  `make format-check`, `make lint` and `make test CONFIG=Debug` were attempted
  but lacked the required provisioned stable LLVM 23/preset directories.
  The ordinary hosted workflow is the authority for those full build/quality
  and differential gates; its exact final-head outcome is reported in the PR.

Negative controls distinguish raw subtraction from exact normalized integers,
sign agreement from full return agreement, extra staging reads from early
termination, and ordinary max/result-only FP substitution from UCRT result and
state effects. Missing/truncated/corrupt evidence is rejected rather than
treated as an empty passing comparison.

The durable offline checks use no native binaries or network access. They
separate [three questions](../evidence-revisions.md) about this evidence.

**Historical integrity** asks whether the retained records are consistent and
bound to the revisions they record:

```sh
python3 -B docs/research/runtime-leaf-qualification/validate_evidence.py \
  historical --require-final --self-check
```

Production sources, `runtime.h` and the provenance authorities are read from the
Git objects of the recorded revisions, never from the working tree:

- The audited files come from audited main `fe170b5`.
- Receipt sources come from each capture revision: `0162114` for local Linux,
  `4f9a483` for Windows and Wine, and `3208f7d` for Darwin.
- The follow-up comes from `f7ec588`.

Later development, such as MEM.1b.1's edit to `tests/CMakeLists.txt`, therefore no
longer fails this check. Producers, harnesses and fixtures in this directory are
retained evidence and must keep the digests their receipts state.

Each receipt's revision must be the head of the ledger run that produced it. The
local Linux receipts must share `fp-linux.json`'s revision. Every capture must
descend from audited main. The check also validates the
[prefixed-NOP follow-up](#prefixed-nop-follow-up):

- Its receipt digests and its binding to capture `f7ec588`, which contains fix
  `201b06c`.
- The unchanged PE identities.
- Translated execution at both optimization levels.
- The historical Darwin receipt must still record the O2 `LIFT_UNSUPPORTED_PREFIX`
  rejection that `capture.json` names.

The self-check corrupts in-memory copies and does not edit the retained evidence.
A bare invocation without `historical` runs the same check.

**Applicability** asks whether those observations' sources still match a
revision. It first repeats the historical check:

```sh
python3 -B docs/research/runtime-leaf-qualification/validate_evidence.py \
  applicability --revision HEAD
```

It reports the source audit and each checked-runtime receipt by their recorded
file digests. Guest translation records no file digests, so it is compared over
the Forge implementation directories (`cli`, `compiler`, `runtime`, `cmake` and
the root build files). Host-library observations do not depend on Forge sources
and are not assessed. At `8a4d8a1` (#48) the results are:

| Observation | Status |
| --- | --- |
| Source audit | `changed`: `tests/CMakeLists.txt`, `docs/guest-memory-architecture.md` and two research reports |
| Checked runtime service, three receipts | `unchanged` |
| Guest translation: O0 executed, O2 rejected at `3208f7d` | `requalified` by the follow-up at `f7ec588`, whose implementation scope is unchanged |

A `changed` status does not invalidate an observation, and neither `unchanged`
nor `requalified` establishes current qualification. Requalification needs a
new retained observation.

**Exit status and history.** Exit status 2 means a recorded revision or record
is missing. Exit status 1 means the evidence is contradictory or corrupted. The
capture commits exist only on the PR #46 and #48 heads. In a shallow or
single-branch clone, fetch them first:

```sh
git fetch --unshallow origin main refs/pull/46/head:refs/remotes/origin/rtp2a \
  refs/pull/48/head:refs/remotes/origin/prefixed-nop
```

Omit `--unshallow` in a clone that is already complete. Alternatively, pass
`--history` with a complete clone. The validator never
substitutes current files. Hosted artifacts in the ledger expire. They are
neither downloaded nor rehashed, and a passing check makes no claim about them.
[Mechanism tests](../test_evidence_revisions.py) run in CTest as
`research_evidence`. Without these revisions, they skip the retained-evidence
mutations and say why.

`strcmp-windows.json` and `guest-windows.json` retain their captured CRLF line
endings so their original byte digests remain valid. A plain `git diff --check`
reports those carriage returns as trailing whitespace. The final whitespace
review applies `core.whitespace=trailing-space,space-before-tab,cr-at-eol` only
to those two byte-exact evidence files and uses the ordinary check for every
other changed file. No repository setting or CI check is changed.

No production code, catalogue, provider selection, memory authority, execution
restriction, regression expectation or publication gate is changed. See the
main report's [Memory and Resource Safety](../runtime-leaf-qualification.md#memory-and-resource-safety)
section for owners, borrowers, retirement order and coverage limits.
