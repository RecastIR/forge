# HOST.1 implementation validation

The final local capture passes all **43 configured Debug CTests**, the selected
**six Release compiler CTests**, and **seven Release runtime CTests**. Formatting
and supplemental analysis of 25 changed translation units pass. The full lint
inventory gate and default sanitizer gate remain unsatisfied for the reasons
below. This report claims no native macOS or Windows execution.

The [machine-readable record](host1/validation.json),
[raw capture](host1/linux-eb9eea9-local.zip) and
[SHA-256/length inventory](host1/retained-files.json) preserve the actual source,
commands, configurations, products and limits. They are local validation
records under the existing [host contracts](../../host-architecture.md), not an
instruction qualification ledger.

## Source identities

| Role | Exact revision |
| --- | --- |
| Original production comparison | `800a1d745473c676c4ab978b728bf84ac67e60b2` |
| Integrated main / review base | `7cfd438fa77baa7feff14261b03a206b8738ffe5` |
| Final implementation producer | `eb9eea914ecc6380643efdfeb92a4872d1186416` |
| Published source commit | `787c994fb99d9be06ae0b5e059b4cda5675028b7` |
| Exact tested and published source tree | `08a23de8e8552457c6e5eb6d58c10329bd894999` |

The integrated base adds accepted CI.4/CI.4a reference observers, process-entry
wrappers and their fixture/review transitions. It changes none of the original
baseline's compiler, runtime, CLI or production CMake sources. The implementation
producer includes that merge and the HOST.1 changes. The final Debug, runtime
and Release captures respectively hash 670, 577 and 648 source/build inputs
before and after execution. All remain unchanged. Retention independently
checked the union of 670 files against both the working bytes and the exact
committed producer.

Source publication used independent Git commit metadata/history because local
Git HTTPS authentication was unavailable. The GitHub Git Data response and a
subsequent fetch establish exact tree equality for the
[published source commit](https://github.com/RecastIR/forge/commit/787c994fb99d9be06ae0b5e059b4cda5675028b7).
Local test results remain attributed to `eb9eea9`; they are not relabeled as
executions of `787c994`. The [producer bundle](host1/producer.bundle) retains the
exact tested merge and original implementation commit `0d92af5`, with `7cfd438`
and its ancestor `800a1d7` as prerequisites. Its verification transcript and the
publication/tree record are in the raw capture. A later documentation commit
does not change this execution identity.

At PR publication, `main` advanced to `f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5`
with accepted PATCH.0/PATCH.0a research. The integration preserves all incoming
research bytes and both sets of documentation index links. That main change
touches only `docs/`; it changes no production, test or build source captured
above. The original capture identities and qualification limits remain intact.

## Environment and configuration

Captures ran on December 8, 2026 on Linux x86-64, kernel `6.18.64`, with CMake
4.5.1 and Python 3.12.16. Compiler/cross-target checks use repository-selected
Clang/LLVM **23.1.5**. The Linux distribution archive is 1,198,896,522 bytes with
SHA-256 `c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`.
The recorded LLVM build has RTTI disabled, so the local compiler configurations
explicitly use `-fno-rtti`. The archive retains individual tool binary identities,
version commands, CMake caches, compiler definitions, flags and compile databases.

Debug compiler/runtime tests use Clang, `FORGE_BUILD_CLI=OFF`, and no sanitizer
instrumentation. Release compiler tests use `-O3 -DNDEBUG`, the same selected
LLVM and no sanitizers. The standalone Release runtime uses GCC 14.2.0. The
separate Clang sanitizer build instruments the runtime and its tests;
**`forge_core` is not sanitizer-instrumented** in these captures.

The resolved native profile is `darwin-arm64-v1`,
`arm64-apple-macosx11.0.0`, generic CPU, empty explicit feature string, Darwin
ARM64 ABI, Mach-O, PIC and small code model. This describes generated native
code, not the Linux build machine or the Windows x64 guest data model. The
target-C native ABI probe IR and generated profile/header bytes are retained.

## Final command outcomes

The raw `final/local`, `final/runtime` and `final/release` receipts contain exact
argument vectors, directories, environment overrides, timestamps and log hashes.
Counts below describe their configured CTest inventories; platform guards and
tests absent from a Linux configuration are not native passes.

| Command/configuration | Actual result | Scope and limit |
| --- | --- | --- |
| Debug build | Exit 0 | Selected Linux compiler/runtime build; CLI disabled. |
| Complete configured Debug CTest inventory | **43/43 passed**, 147.58 s | Includes all seven runtime tests and the existing compiler, fixture, evidence and contract consumers. It is the complete configured inventory, not the native Darwin inventory. |
| Release compiler build and selected CTests | **6/6 passed**, 4.48 s | `fixtures`, `native_abi_contract`, `target_contract`, `native_archive_contract`, `executable_contract`, `executable_object`; no CTest skips in this selected run. |
| GCC Release runtime | **7/7 passed**, 2.17 s | Runtime contract, process admission, memory, sleep, host output, shared startup and C ABI smoke. |
| `make format-check` | Exit 0 | Repository formatting gate. |
| Required `make lint` with the local compile database | **Exit 2; gate blocked** | The guard reports 12 missing first-party compile commands: seven CLI units and five native integration harness units. The inventory guard was preserved. |
| Explicit full-file clang-tidy analysis of 25 changed, compiled units | Exit 0, 70.40 s | Supplemental scope is retained by exact filename. It does not replace the required full-project inventory. Existing advisory warnings remain visible. |
| Default ASan/UBSan run of the two new runtime tests | **CTest exit 8; both fail at LSan shutdown** | LeakSanitizer reports its ptrace/`ptrace_scope` restriction. This required default gate is failed/blocked, not fixed by the following run. |
| Runtime ASan/UBSan supplement with `ASAN_OPTIONS=detect_leaks=0` | **7/7 passed**, 70.93 s | Leak-disabled supplemental execution only; no leak-qualification or compiler sanitizer claim. |

The single new lint suppression is test-only: an enum cast to representable
`uint8_t` value 99 deliberately supplies an unadmitted stream selector. No
production suppression or quality policy was added to obtain these results.

## What the focused checks establish

The target tests exercise default/explicit profile agreement, contradictory
guest facts, unavailable target/ABI refusal, module triple/layout/features and
output preservation after rejection. Independent target-C layout observations
validate emitted native fields, pointer shape, calling signatures and ABI
attributes. The target-native C++ observation branch is production-host-only;
cross-compilation does not execute it.

The 14-case archive/object suite builds actual cross-target C and C++ Mach-O
record witnesses and checks wrong role, missing/duplicate record, packing,
pointer/architecture/format, mixed/truncated products, size/digest corruption,
deployment requirements and contradictory platform metadata. Generated objects
must declare the exact macOS 11.0.0 profile floor. Independent runtime/startup
archives may impose a higher floor, which the linked product must satisfy.
Transient mutation objects/archives use normal test cleanup; their bytes are
not falsely presented as retained artifacts.

Ownership checks cover acquisition failure, borrowed originals, owned duplicate
release, allocation rollback preserving the prior owner, exact write-prefix
settlement, move behavior and pipe EOF. Shared startup tests check failure
precedence and one destruction after successful creation, preserving tagged
results including 0, 42, 255, 256, a high-bit DWORD and a 64-bit value. These
structured helper observations do not prove an OS process exit interface.
The archive snapshot regression also closes descriptors 0–2 in a child and
checks that the private snapshot remains correct without retaining reused
standard descriptors. LLVM contexts/target machines, stream owners and staging
files retain their explicit ownership and cleanup contracts.

## Baseline and development observations

At original baseline `800a1d7`, the retained GCC Debug runtime log records
**5/5** existing tests passed; the Clang compiler/fixture subset records
**9/9** passed; the four diagnostic/historical/qualification consumer suites
record **4/4** passed. These are separate scopes, not one full baseline suite.
The runtime baseline has a CTest log and configuration cache but no captured
outer command receipt or before/after source manifest. That provenance limit is
preserved rather than retroactively strengthened.

Raw `development/` logs are explicitly uncommitted/pre-final observations. They
retain earlier failures and subsequent focused replays, including diagnostic
vocabulary drift, frozen BUILD source fixtures, CPU observation applicability,
ABI observer shape, build fixture and formatting/lint integration. They are not
executions at `eb9eea9` and do not supersede the final source-bound captures.

The historical BUILD.0 fix preserves all original producer/source/workflow
digests and uses a verified original-source snapshot for its v1 vocabulary and
hermetic histories. It grants no HOST.1 capture compatibility with that old
compiler contract. The existing full-Git historical replay remains a separate
hosted requirement. For CPU observations, all eight accepted `.v1`–`.v4`
records remain unchanged; two `.v5` successors bind the integrated build and
diagnostic consumers. Exact transitions validate against both `7cfd438` and the
original `800a1d7` baseline. No form, admission, projection, expected result or
required configuration is weakened, and no synthetic validator result grants
instruction qualification.

## Retained inputs and replay

The raw archive contains **806 members**, including all **266 generated fixture
files** for each final compiler configuration: 255 EXEs, ten DLLs and one
provider metadata JSON. Their Debug and Release bytes agree exactly. The five
whole-process candidates in the [qualification plan](../host-contracts-qualification.md)
are now concretely retained under `fixtures/debug/` and `fixtures/release/`:

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| `hello.exe` | 3,072 | `a7d85dfd0525cfeefc5f3a32b020623f956ff91dd9af644ba3c436d6b96445a3` |
| `executable-import-thunk.exe` | 3,072 | `864fc38a7a754f808255fd74293ed48bebd021b875510b50ec3bd2d0b1ce5b3d` |
| `executable-call.exe` | 2,560 | `2c6ba9b129d04332000b2e6f5beefa80a36fccb2e12d7a91695884a9e616edb7` |
| `executable-data.exe` | 3,072 | `704a7a1051e3f41f63fc19388178cda4b53252d52869836fcc60eabd373d5e06` |
| `executable-dynamic-tls.exe` | 5,120 | `30ddca4ce5e4cd895de6fe427a4e24bcfb13738f3bee027608dbea51370df251` |

These are input materialization records, not R/W/D executions. The separate
`memory/overlap` differential supplement is not materialized by these captures.
The plan retains its independent observer and completion gates, including the
call/data fixtures that remain outside CI.4's selected terminating entry recipes.

`linux-eb9eea9-local.zip` is **1,310,868 bytes**, SHA-256
`280742df9929d57479002bb9e9dfb4283e5b7854e726cbd0afb316049a3d968f`.
Every member's length and SHA-256 was reread from the completed ZIP and checked
against the inventory. Large compiler/runtime/test binaries and tools are bound
by exact hashes, lengths and configuration rather than duplicated in the ZIP.
The independent probe IR, generated profile header, caches/flags, fixture inputs,
receipts, logs, source/publication proof and producer bundle are retained as bytes.

To recover the exact tested source after fetching the prerequisite main history:

```sh
git bundle verify docs/research/host-portability/host1/producer.bundle
git fetch docs/research/host-portability/host1/producer.bundle \
  refs/host1-bundle/producer-eb9eea9:refs/host1/validated-producer
```

Use the recorded commands and configuration/tool identities when replaying.
Recomputing archive/member hashes checks retained bytes; it does not by itself
establish correct native execution.

## Qualification boundary

The local execution machine is Linux x86-64. Cross-generated ARM64 Mach-O objects
can establish target/layout/archive admission properties, but do not execute
Darwin instructions. A Linux runtime mechanism test does not qualify native
Darwin startup, native linking or the Windows backend. The emitted object floor
is macOS 11.0.0; separately built runtime/startup archives and the final image
may require a higher deployment version.

Native macOS Debug/Release integration and differential execution, the full
required ASan/UBSan gate, complete lint inventory and hosted quality/regression
results remain separate acceptance evidence. No hosted run is claimed by this
record; the PR's existing workflows supply those results under their actual
publication commit. Windows native target/ABI/mechanism execution and the
complete R/W/D matrix are downstream HOST.2/3 obligations. No result in this
local report fills a missing native arm or grants new CPU admission.
