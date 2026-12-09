# HOST.1a correction and native qualification

HOST.1a addresses three findings in the reviewed HOST.1 implementation: the
missing-`opt` configuration test is masked by its missing Clang prerequisite;
native ABI validation must follow actual runtime-facing bindings; and native
archive admission must bind the implementation members as well as their
compatibility observation. The production pair remains Windows x64 → macOS
ARM64. Implementation completion and production merge readiness are separate
claims.

This report first preserves the completed **historical HOST.1** native run.
Those observations are useful baseline evidence and do not qualify subsequent
HOST.1a changes. The original [local HOST.1 report](host1-validation.md), its
`eb9eea9` producer, raw capture, manifests and producer bundle remain unchanged.

## Reviewed source and main reconciliation

| Role | Exact identity |
| --- | --- |
| Reviewed PR #81 head / historical run head | `8a13178853461d0887545ce5f9f8ee7a12ec4118` |
| Historical Actions checkout actually executed | `7d9e119b6a67d2ffa87fdfcee89b0a9f1aaeac68` |
| Historical Actions merge base | `f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5` |
| Exact tree shared by reviewed head and executed merge | `81ba629f385104bf36c1b430b19c85293ae247c1` |
| Initial accepted main before HOST.1a corrections | `d506ded76d20c8575bbf78373a9eb147659e0770` |
| Initial HOST.1a reconciliation commit | `dd56a444a02b0ff3e1467f1ffe6ea405144e05ec` |
| Accepted main integrated before the first corrected-source capture | `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` |
| CPU.3c/IO.2a integration commit | `b6218836aeb758f8895ed64107f7d45cdf055a9e` |
| First corrected-source capture, before the later main integration | `7f8f64760930321b36f72615842b8c3540fe9121` |
| Accepted main integrated before final local qualification | `49405676941d95289b7e6fd7d3993eed2519ae0f` |
| Actual final local producer | `10c88dee41499c2d2c1e4e602467dffeb2c60e1b` |
| Actual final local producer tree | `c9a50e9939af7e9692fd0e53f5d0611c8c570d85` |

The run metadata identifies the PR head; the raw checkout logs independently
identify the Actions merge checkout. The retained Git commit response confirms
that the merge has the same complete tree as the reviewed head. The records
retain both identities rather than attributing execution to the head alone.

The subsequent accepted main change adds NET.1/NET.1a research documentation.
Its reconciliation changes no production, test, build or workflow source from
the reviewed head. The existing HOST.1 receipts and accepted historical CPU and
BUILD contracts retain their original identities. Networking research does not
implement another native host or admit guest networking.

The later integration brings accepted CPU.3c independent references and
architectural observations (`a6a96f2`) and IO.2a architecture reconciliation
(`9860bc2`) into HOST.1a before final local qualification. The overlapping
qualification registries were reconciled against accepted main as described
below. The accepted BUILD historical-summary tests and CPU observation
semantics are retained; neither merge is relabeled as the producer of the
original HOST.1 results.

During the first corrected-source capture, main advanced to `4940567` with
ARCH.2 (`9a2c31a`) and CPU.3d (`4940567`). HOST.1a retains those accepted source
changes, including the six bounded sequence forms, their fixtures and existing
hosted gate selections. ARCH.2 remains a proposal requiring separate
architectural acceptance. The `7f8f647` capture remains an intermediate source
observation; the later integrated source receives a separately identified final
capture. No intermediate or historical execution is relabeled as the final one.

## Historical native run 48132348039

The [Actions run](https://github.com/RecastIR/forge/actions/runs/48132348039)
completed on December 8, 2026, attempt 1, with overall conclusion **failure**.
The [retention receipt](host1a/historical-ci.json),
[raw archive](host1a/historical-ci-48132348039.zip) and
[SHA-256/length inventory](host1a/historical-ci-files.json) preserve its results.

| Job | Actual outcome | Evidence and limit |
| --- | --- | --- |
| `macos-sanitize`, `147713707542` | **66/67 CTests passed; 1 failed; 0 skipped.** Configure and build succeeded; CTest returned 8. | `required-tests.xml`, `LastTest.log`, `LastTestsFailed.log` and complete job log agree that `build_config` failed. This is the task-related F1 regression, not an unrelated infrastructure failure. |
| `macos-presets`, `147712524377` | **Succeeded.** | Release, Xcode Debug and Xcode Release each passed their selected `fixtures`/`cli` pair. The producer also records layout checks and lint success. These selected pairs are not the complete native Debug/Release test inventory. |
| Presets-owned macOS analysis | **149 translation units; every whole-file and changed-line phase returned 0.** | `analysis.json` records `scope=owned`, `complete=true` and the exact executed merge. This is historical full-inventory lint evidence, separate from the narrower original local analysis. |
| `macos-dev`, `147713707501` | **Cancelled; no runner or steps recorded.** | Job metadata has `runner_id=0` and an empty step list. The log endpoint returned HTTP 404 `BlobNotFound`; the error is retained. No Dev execution or specific cause of cancellation is inferred. |
| `regression-gate`, `147773598675` | **Failed; exit 1.** | The complete coverage and qualification reports retain absent Dev stages, failed sanitizer stage, skipped reference/differential dependencies and missing fresh evidence. They are not waived or converted to passing qualification. |

The sanitizer failure is exact:

```text
BuildConfig.test_missing_differential_tool_ignores_path
expected: Missing required LLVM tool 'opt'
observed: Missing required LLVM tool 'clang'
```

The controlled selected-package fixture omitted Clang. The independent target-C
observer correctly required that package's Clang before differential discovery
could inspect `opt`. An unrelated tool on `PATH` did not satisfy the selected
package. The correction supplies the legitimate prerequisite and preserves the
original missing-`opt` assertion; independent cases cover Clang selection and
observation failure. The [consumer matrix](../../building.md#required-tools-by-consumer)
documents the discovery boundaries.

The historical sanitizer successes include `native_abi_contract`,
`native_archive_contract`, `target_contract`, `runtime_target_profile`,
`runtime_host_output`, `runtime_startup_contract`, `executable_contract`,
`executable_object`, `native`, `native_executable`, `native_console`,
`compilation_scalability_summary` and the historical research/evidence tests.
The receipt retains every CTest result, including its duration. These passes
support the behavior those versions actually tested; they do not establish the
missing F2/F3 guarantees or qualify the corrected validators.
The existing function-level `differential` CTest also passed. The later
whole-executable Debug/Release differential stages remain skipped or unexecuted
in the retained gate report; that CTest does not replace them.

### Native environment and scope

The retained producer reports ARM64 macOS 26.7.2, Xcode 26.6 (17F113), SDK 26.5
(25F70), CMake 4.5.1 and Python 3.12.10. Sanitizer configuration identifies the
native C/C++ compiler as AppleClang 21.0.0.21000101 through `/usr/bin/cc` and
`/usr/bin/c++`. The independent target-C observer and LLVM consumers select the
separate LLVM 23.1.5 installation. The selected macOS LLVM archive has SHA-256
`503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b`.

The sanitizer preset instruments the configured compiler, runtime and test
components with the existing ASan/UBSan settings. The complete sanitizer gate
still failed because `build_config` failed. The successful historical native
execution does not erase the original Linux default LeakSanitizer failure;
that earlier leak-disabled supplement remains separately scoped in the
unchanged local report.

The presets producer records observed native deployment floors of macOS 26.0
for its Release executable and 26.5 for its Xcode products. These are actual
product observations, independent of the generated guest object's exact
`macosx11.0.0` code-generation profile. No macOS 11 deployment claim follows
from these executions.

### Retention and integrity

The archive retains complete connector-decoded UTF-8 logs for sanitizer,
presets and the regression gate, including their returned BOM and final newline.
Their hashes identify those retained bytes; no independently downloaded GitHub
log ZIP is claimed. Five original artifact ZIPs are retained byte-for-byte:

| Artifact | GitHub artifact ID | Retained bytes |
| --- | --- | ---: |
| `native-timings-sanitize-a1` | `16206571717` | 17,029 |
| `native-diagnostics-sanitize-a1` | `16206506645` | 54,751 |
| `quality-presets-a1` | `16210092013` | 5,796 |
| `diagnostics-presets-a1` | `16210895104` | 431,378 |
| `regression-coverage` | `16210108228` | 63,813 |

Every retained artifact matched the GitHub-advertised SHA-256 and byte length;
every ZIP member passed integrity inspection. The inventory records both outer
archive members and inner artifact member identities. Full run/job/merge
metadata, the unavailable Dev-log response, original relevant workflow/build
source bytes and the bounded retention script accompany the artifacts. The
complete artifact listing is retained; unrelated Windows input/reference ZIPs
are listed but not copied into this bounded native-evidence archive.

The resulting 27-member retention archive is 873,667 bytes with SHA-256
`b4188770fed3f9cd7371a5c7186b0e6b2488e9cd93138866ed8cb0de9c8b5150`.
Retention used read-only API operations and performed no workflow dispatch,
job rerun or remote write. Byte integrity is not execution attestation or a
proof of semantic correctness.

## Pre-correction reproductions

The [pre-correction archive](host1a/before-corrections.zip) and
[byte/hash inventory](host1a/before-corrections-files.json) retain the original
acceptance failures, separate from final corrected-source tests. Source bytes
were checked against each receipt and its exact Git revision during retention.

| Finding | Actual source and observation | Limit |
| --- | --- | --- |
| F1 | Clean reviewed `8a13178`: a controlled selected LLVM package without Clang fails at the Clang prerequisite before the intended differential missing-`opt` boundary, even with the real tool directory on `PATH`. Exact CMake command, environment and stderr are retained. | This local reproduction is a Linux configuration observation. The exact macOS-only unittest failure is independently retained in run 48132348039 above. |
| F2 | Actual producer `dd56a44`, whose relevant source bytes match reviewed `8a13178`: the previous validator accepts a positive control and three LLVM-valid mutants—missing accessor, an incompatible `i64()` accessor, and an incompatible `i64(ptr)` function actually bound in the descriptor while the correctly named entry remains unused. | Static LLVM validation only. The emitted IR, every mutant, reproduction source, original independent C observation and logs are retained. Initial failed link/setup attempts remain identified as failed; they are not successful reproductions. |
| F3 | Clean reviewed `8a13178`: the previous archive gate accepts the actual production `runtime/src/startup.cpp` compiled normally and with `-fpack-struct=1`, each accompanied by the same unchanged compatible startup observation and a same-target ordinary fixture member. | Real target-C++ compilation and Mach-O archive admission, with no native target execution. The additional ordinary member is explicitly synthetic; the incompatible startup translation unit is production source. |

For F3, the independent C++ layout witness observes artifact size/alignment
changing from 96/8 to 92/1, entry-RVA/PE-entry-RVA offsets from 24/32 to 20/28,
and process-result size/alignment from 40/8 to 36/1. Actual compiled objects,
both archives, layout IR and disassembly are retained. This demonstrates the
gap between a correct separately compiled observation and incompatible actual
implementation compilation; it is stronger than a compatibility-record byte
mutation alone.

The F2 host reproduction executable and host object files are represented by
their recorded lengths and SHA-256 identities; their multi-megabyte bytes are
not duplicated. Its source, observer and mutant IRs remain retained. All F3
target objects and archives are small and retained in full. These before-fix
records do not establish that any correction has passed.

## Existing observation contracts

The first corrected-source integration at `7f8f647` preserved all 20 then-current
accepted-main observation objects and added seven distinct `.host1a.v1`
successors. The final [qualification associations](../../../tests/differential/qualification-associations.json)
preserve all **33** objects from accepted CPU.3d main `4940567` and those **seven**
earlier HOST successors unchanged, then add **13** current successors: seven
`.host1a.v2` contracts and six first `.host1a.v1` sequence contracts. The registry
therefore contains **53** objects. The existing
[review baseline](../../../tests/differential/qualification-baseline.json)
records exact transitions against both accepted main and `7f8f647`. Each new
successor changes only its identifier and
the source hashes of four files already inside the conservative observer scope:
`CMakeLists.txt`, `tests/CMakeLists.txt`,
`tests/differential/differential.py` and
`tests/differential/lift_diagnostics.py`. The scope itself is unchanged;
`tests/integration/test_executable.py` is not part of that scope.

All **21** accepted-main form definitions retain their semantics. Eighteen
projected form digests change solely because they select successor observation
contracts. CPU.3d owns the six additional sequence forms; HOST.1a changes no
instruction or sequence admission. Guest
assembly, initialization, manifests, selected case definitions, inputs,
expected outcomes, comparison policy, required configurations, admission and
unresolved obligations remain unchanged. Structural acceptance is not fresh
execution qualification; current qualification still requires applicable
evidence for every required configuration.

HOST.1 and accepted CPU.3c independently allocated the same two arithmetic
`.v5` identifiers to different source identities. The current registry keeps
the accepted-main objects. The original HOST objects are not renamed or
rewritten: their complete associations and baseline remain byte-identical to
reviewed `8a13178` in the unchanged
[HOST.1 raw capture](host1/linux-eb9eea9-local.zip), at
`review/producer-qualification-associations.json` and
`review/producer-qualification-baseline.json`, with the actual source retained
in the original producer bundle. Their respective SHA-256 identities are
`fa3cec41fa8106ca75eea6c02a680b8d312b3810b64a5d733157a365f5ee1653` and
`6c9dfbc7866bebff7c3ea12f61fdea3e7a5d54458a3f3c471b25bb682e269860`.
Historical validation uses those original documents and source, independently
of current applicability. This follows the shared registry's existing
producer-scoped reconciliation approach and introduces no HOST ledger.

The original hash-checked BUILD source fixture and all original HOST.1 local
receipts were compared byte-for-byte with reviewed `8a13178` during retention
and remain unchanged. HOST.1a does not rewrite historical compiler contracts or
claim that the corrected compiler satisfies an older measured producer scope.

## Corrected implementation qualification

The corrected implementation is complete and locally checked at the exact
producer above. **Production merge readiness remains open.** The
[machine-readable summary](host1a/validation.json),
[raw local capture](host1a/linux-10c88de-local.zip),
[retained-file inventory](host1a/retained-files.json) and
[producer bundle](host1a/producer.bundle) preserve the actual results. These
artifacts use the existing HOST local-retention conventions; instruction and
execution qualification remain owned by the existing shared infrastructure.

The final capture ran on Linux x86_64 with selected LLVM/Clang 23.1.5, CMake
4.5.1 and Python 3.12.16. The standalone Release runtime used GCC 14.2.0.
Compiler configurations used `FORGE_BUILD_CLI=OFF` and `-fno-rtti` to match the
selected LLVM package's disabled RTTI. The independent observer still compiled
for the canonical `arm64-apple-macosx11.0.0` profile with generic CPU. Neither
Linux execution nor cross-generated Mach-O objects establish Darwin execution
or a macOS deployment qualification.

### Final local results

| Executed check | Actual result and scope |
| --- | --- |
| Debug compiler/runtime configure and build; complete configured CTest inventory | **46 passed, 1 skipped, 0 failed**, out of 47 configured CTests. `unicorn_reference_reset` skipped because pinned Unicorn is unavailable. This is the configured Linux/core inventory, not the native CLI/integration inventory. |
| `build_config` within Debug | **20 passed, 5 skipped**, out of 25 unittest cases. The independent Clang controls execute; the corrected missing-`opt` test remains macOS-only and is not claimed as freshly executed here. Other environment-specific skips remain visible in the raw test log. |
| Native target/ABI/archive/executable-contract/object checks in Release | **6/6 CTests passed**, including fixture generation. The compiler core and both runtime archives built in Release; this is the selected contract subset, not the full Release test inventory. |
| GCC standalone Release runtime build and CTests | **7/7 passed**. Runtime-only configuration remains independent of the compiler LLVM package. |
| Native archive admission | **27/27 unittest cases passed** in Debug and Release. Most inventory members are explicitly SDK-free mechanism fixtures; the shared startup and contract translation units also use production source. The packed-startup case keeps the compatible archive-level observation and rejects the actual incompatible implementation compilation. |
| `make format-check` | **Passed**, exit 0. |
| Required `make lint LINT_DATABASE=.../core/compile_commands.json` | **Blocked**, exit 2. The complete-inventory guard identifies seven missing CLI and five missing native integration harness commands. The guard was not changed or bypassed. |
| Supplemental full-file clang-tidy on 25 changed compiled translation units | **Passed**, exit 0, after the narrowly scoped LLVM annotation correction below. Whole-file safety/maintainability and changed-line phases both run. This does not replace the missing full native inventory. Advisory maintainability diagnostics remain in the raw output. |
| Default ASan/UBSan selection | **3 instrumented tests failed at LeakSanitizer shutdown; fixture generation passed**, CTest exit 8. `native_abi_contract`, `runtime_host_output` and `runtime_startup_contract` each report the environment's ptrace restriction. This is not a successful default sanitizer gate. |
| Explicit `ASAN_OPTIONS=detect_leaks=0` supplement | **13/13 CTests passed**: fixture generation, five compiler/target/ABI/archive/object contracts and all seven runtime tests. Forge compiler core, runtime and selected tests were instrumented and exercised; the external LLVM package was not instrumented. Leak freedom and complete native sanitizer qualification remain unestablished. |
| Shared qualification structural comparison | **Passed against both** accepted main `4940567` and earlier HOST producer `7f8f647`. All 13 current contracts retain their actual owner identities. This is structural/current-applicability evidence, not fresh CPU execution qualification. |

The final Debug capture also executes the accepted CPU.3d sequence test suite
and all 76 qualification-model cases successfully. Python suites can contain
their own environment skips even when their enclosing CTest passes; their
complete output is retained. The separately recorded development checks include
64 passing evidence-model cases and one pinned-Unicorn skip, without assigning
those earlier commands to the final producer.

Exact command arrays, working directories, explicit environment overrides,
exit codes, durations and log hashes are retained in `final/receipt.json` in the
raw ZIP. It records every configure/build/CTest/quality command, tool versions,
the selected LLVM operand-header identities and archive-product hashes.
`final/snapshot.json` binds the copied CMake caches, compile databases, generated
ABI IR/headers, member inventories/configuration, generated fixture bytes and
test-executable identities. All **1,866 tracked source files** had identical
before/after hashes, independently checked against the producer commit. Large
tools and host test executables are identified by SHA-256 and byte length rather
than duplicated as binaries. Transient negative-test objects follow normal
test cleanup; their post-cleanup bytes are not claimed as retained.

### Intermediate capture and lint correction

The earlier complete capture at `7f8f647` and tree
`15ec0c5be6c2b5043b1f126dbd7085d994a0338f` remains under
`intermediate-7f8f647/` in the raw archive. It passed 45 Debug CTests with one
skip, six selected Release CTests, seven GCC runtime CTests and the thirteen
leak-disabled sanitizer checks. Its required lint was blocked and its
supplemental analysis **failed**, exit 1. Those results retain their original
source and commands; they are not rewritten as the final run.

The failed analysis reached three additional LLVM 23 co-allocated operand
expressions: the unary-instruction and GEP accessor macros, and
`User::setOperand`. The retained traces all access operand zero through LLVM's
valid allocation prefix after the applicable index assertions. The bounds
checker models that prefix separately from the C++ object. The final source
extends the existing exact-expression overlay to those three upstream lines;
it neither changes LLVM code nor disables the checker globally. The selected
header spellings must match, and the exception remains specific to those
expressions and that checker. This is not proof of every possible operand
caller or future macro implementation. See the
[canonical lint explanation](../../cpp-style.md#running-the-checks).

Private enum tags and constants also adopt the repository's naming style. Their
explicit archive assembly symbol strings, enumerator values, local linkage,
retention attributes and record representation remain unchanged. BUILD header
identities change because the source bytes changed. The final archive and ABI
tests exercise that resulting producer, and supplemental analysis exits zero.
The bounded traversal's nesting and same-typed actual/reference parameters were
reviewed with their callers; no global maintainability suppression was added.

### Retained-source integrity

The final local ZIP contains **2,134 members**, is **6,301,679 bytes**, and has
SHA-256
`bae2f8eb92bc5e4d68d18b0c31b4c496a78845dc1610d3c444c2ba8d9f9b74a6`.
Every member name, byte length, SHA-256 and ZIP CRC was verified. The producer
bundle is **2,615,868 bytes**, SHA-256
`ecfbf22442d54de3c8b6cdc9d4ab1afce6caf53fff7f486e83466a6da0c47338`.
Both exact producer trees were reconstructed in a fresh repository seeded only
with accepted main `4940567`, without object alternates. All 1,866 final and
1,841 intermediate source paths and hashes matched, and Git integrity checks
passed. The summary records the bundle's five actual prerequisite revisions;
each is supplied by accepted main.

All 32 preexisting historical evidence files remained byte-identical. Their
original ZIP inventories, nested CI artifacts and original producer bundle were
verified separately from current applicability. The final narrative and these
retention files are subsequent documentation additions; they are not included
in the earlier executed source tree or assigned its execution identity. Frozen
external capture-driver bytes are retained, but those drivers were not
separately hashed before invocation; the record does not claim that additional
execution-attestation guarantee.

### Source publication

GitHub source publication
`8c1a3b1ba97b8c39a9abd928c8450321f1575fd2` has the exact tested tree
`c9a50e9939af7e9692fd0e53f5d0611c8c570d85`. A Git fetch of that published
commit independently confirmed the tree and its parents: reviewed PR head
`8a13178` and accepted main `4940567`. Command-line Git HTTPS credentials were
unavailable, so the connected GitHub publication created independent commit
metadata. Local test receipts remain attributed to the actual `10c88de`
producer, preserved in the source bundle. The source-publication mapping in
the summary records this distinction explicitly. Subsequent publication of the
report and retention artifacts changes documentation only and claims no new
execution.

### F1–F3 resolution and remaining limits

| Finding | Corrected behavior and authoritative owner | Regression and qualification boundary |
| --- | --- | --- |
| F1 — wrong prerequisite masks missing `opt` | BUILD/toolchain discovery supplies selected-package Clang to the controlled differential fixture while retaining the missing-`opt` assertion. Independent real configuration controls distinguish missing Clang, explicit contradiction and failed ABI observation; optional consumers remain independent. | Local Clang controls and complete configured build suite pass. The original macOS failure is retained above. A fresh corrected macOS missing-`opt` execution remains required. |
| F2 — actual runtime-facing bindings incomplete | Compiler emission/validation follows C-derived process and checked-image accessors, their actual immutable descriptors, process-entry fields and initializer/termination call arguments. Required signatures, ABI attributes, versioned structure relationships and artifact roles survive optimization admission. | Debug/Release and focused instrumented checks pass. Checked-image positives use real `add.exe` and `image-ranges-8.exe` before/after O2. Dedicated checked-accessor controls cover missing definition, public-name change and internal linkage; they do not independently exercise every new image-row or call-operand rejection rule. Static comparison does not establish executing native ABI correctness. |
| F3 — detached observation does not bind implementations | BUILD derives the expected source/member inventory independently of the selected archive. Every actual implementation TU emits its source/header/recipe identity and observed native properties. Darwin admission checks the complete snapshot, role, inventory, coherent producer, ABI, platform and deployment requirements. | Cross-target admission cases reject the mixed same-target packed production startup member with a correct companion observation. The new native publication regression checks both archive roles, prior destination bytes/permissions, unchanged originals and complete staging cleanup, but is **unexecuted on Linux**. Real production runtime/startup archive admission remains part of native qualification. |

The [architecture](../../host-architecture.md#target-sensitive-llvm-and-native-abi) and
[archive compatibility contract](../../host-architecture.md#runtime-and-startup-archive-compatibility)
remain the canonical mechanism and trust descriptions. Supported producer
identity, inspected composition and structural compatibility do not authenticate
an arbitrary third-party implementation or prove its semantics.

### Memory and Resource Safety

The ABI validator owns its parsed C observation module within a longer-lived
LLVM context. Callback signatures and symbol views borrow that observation;
worklists and descriptor references borrow the caller-owned generated module.
Both modules remain live and unchanged during traversal, no borrow escapes,
visited sets bound cycles, and structure/constant/index checks precede dependent
dereferences. Positive generated forms, supported optimization and rejection
controls execute under the focused compiler ASan/UBSan supplement. That
supplement does not verify arbitrary initialization-body semantics or leaks.

Archive inspection owns its buffers and member objects. Results copy inventory
indices and producer values rather than retaining member-storage views. Existing
snapshot RAII owns the selected input bytes, and the linker receives those same
private paths. Existing closed-standard-descriptor, snapshot, destination and
object-publication checks remain successful. The newly added archive-rejection
transaction test requires native macOS execution before its destination and
cleanup claims are qualified.

Runtime output owners retain their move/release, duplicated-descriptor,
allocation-failure rollback and partial-output settlement tests. Shared startup
retains one cleanup attempt after successful creation and preserves the primary
tagged guest outcome. All seven runtime tests pass in Release and the explicit
instrumented supplement. A cleanup attempt is not proof of successful
reclamation, and default leak checking remains open.

### Required native qualification

Fresh macOS ARM64 primary Debug/Release, native executable and console
integration, independent ABI observation, actual runtime/startup archive
compatibility, differential execution, full required lint, full applicable
ASan/UBSan and existing regression acceptance remain required. The historical
run and Linux captures cannot fill those requirements. The existing workflow
and ordinary native allocations are retained; HOST.1a adds no workflow, retry
budget, timeout change or new guest/host admission. PR #81 remains a draft and
must remain unmerged until its production qualification requirements are met.

## Merge reconciliation against main `9922c20`

The follow-up conflict resolution integrates accepted main
`9922c203d352dc5d20288d81103f142a4a7515ce` (BUILD.0c, ARCH.3 and BUILD.1a)
with prior HOST head `1cd4591a2768bffa6a5cf49da21f9ca604c7f1c4`.
The exact tested merge producer is
`668562a195a8fafc7aa23ca24cbf865003cef59a`, with tree
`50b854764cbe93fc60bbce14ac243cd7f41cf669` and those two parents. It was fetched
from GitHub and checked against the locally resolved tree before final
qualification. The earlier captures above retain their original source and
result identities; this section records a separate integration execution.

### Conflict resolution and preserved contracts

The twelve textual conflicts were resolved by preserving both parents' applicable
behavior. Native output now uses BUILD.1a's detached `PublicationIdentity` and
owned `NativeCompilation` handoff. It copies target/tool settings and the original
artifact role, validates and serializes the source module, then permits the CLI
to release its image, module and context before backend tools. HOST's optimized
ABI admission, private archive snapshots, member compatibility, deployment floors
and final publication checks remain active. Delayed publication rechecks archive
aliases before acquiring its snapshots.

The incoming input-publication fixture now supplies the legitimate resolved
native target before its existing alias, rollback and I/O tests. This preserves
their intended condition and the production admission checks. CMake and analysis
ownership inventories retain both the backend-lifetime tests and all HOST tests.

The benchmark merge keeps BUILD.0c's bounded validation and profiler cleanup,
BUILD.1a's immutable observation contracts, and HOST's original BUILD.0 source
fixture. A new [pinned BUILD.1a source fixture](../../../tests/benchmarks/compilation/fixtures/README.md)
contains 22 exact files from accepted main for hermetic synthetic-source tests.
It does not qualify HOST's changed compiler as the historical BUILD.1a producer.
All eleven reviewed contract/identity maps and the original BUILD.0 fixture remain
unchanged. The updated canonical host documents retain historical phases and
record ARCH.1/ARCH.2 acceptance separately from pending ARCH.3 recommendations.

The shared registry preserves all 66 distinct historical observation objects from
both parents and adds thirteen current successors, for 79 objects. The seven
ordinary cases select `.host1a.v3`; six sequence cases select `.host1a.v2`.
All 21 form semantics remain unchanged. Eighteen projected digests change only
with the selected observation references. Exact transitions are checked against
both parents, with no historical execution reassigned to the merge.

### Actual merge validation

The execution environment remains Linux x86_64 with LLVM/Clang 23.1.5 and CMake
4.5.1, compiler-core configuration and disabled RTTI matching the selected LLVM
package. All 2,155 tracked source files had identical before/after SHA-256 values
and independently matched the exact tested Git producer.

| Check | Actual result |
| --- | --- |
| Debug configure/build and complete configured CTest inventory | **49 passed, 1 skipped**, out of 50. `unicorn_reference_reset` lacks pinned Unicorn. Individual Python suites retain their own environment skips in the full log. |
| Nested build configuration suite | **20 passed, 5 skipped**, including the still-unexecuted macOS-only missing-`opt` control. |
| Nested compilation summary and qualification-model suites | **242 passed** and **76 passed**, respectively. |
| `make format-check` | **Passed**, exit 0. |
| Required `make lint` | **Blocked**, exit 2, by seven CLI and five native harness compile entries missing from this Linux/core configuration. The complete-inventory guard remains intact. |
| Supplemental full-file clang-tidy | **Passed** for ten merged translation units, including all four allocation-injection variants. Advisory diagnostics and their review remain retained. |
| Default ASan/UBSan ownership selection | **Three failures at LeakSanitizer shutdown; fixture setup passed**, exit 8. `input_lifetime`, `lift_command` and `backend_lifetime` report the environment's ptrace restriction. |
| Explicit `ASAN_OPTIONS=detect_leaks=0` supplement | **7/7 passed**: fixture setup, input/backend lifetime, lift command, native ABI, executable contract and native object checks. Forge compiler core and selected test/CLI executor code were instrumented and exercised; external LLVM/tools were not. |
| Structural qualification against both merge parents | **Passed**, zero validation failures and matching current source hashes. This does not establish fresh instruction execution qualification. |

### Memory and Resource Safety

The handoff retains owned values and staging, with no original frontend/LLVM
borrow. Constructor failure unwinds the staging member; successful construction
always initializes it before exposing the noncopyable, nonmovable object. The
optional-access analyzer advisory was reviewed against that invariant; no
suppression was added. The existing lifetime tests exercise constructor failure,
abandonment, owner destruction, borrowed publication and the single-attempt
boundary. Optimizer-result validation owns a separate module whose context
outlives it. Archive inspection and linking use the same private snapshots.
A separate source review found no blocking integration or ownership issue.

Default leak checking and successful native Darwin linking remain unqualified.
The native archive-rejection transaction regression still requires macOS. These
limits are unchanged by the passing local supplement.

### Retained merge evidence

The [machine-readable merge summary](host1a/merge-9922c20-validation.json) and
[raw merge capture](host1a/merge-9922c20-linux.zip) retain commands, outcomes,
full CTest logs and JUnit, source hashes, CMake caches/compile databases, generated
ABI/member metadata, test-product identities, and the development reconciliation
checks under their separate scope. All 145 ZIP members were checked byte-for-byte
and passed CRC validation; its embedded inventory gives member lengths and hashes.
The archive is 704,455 bytes, SHA-256
`0872504c86cf33e384030133428842fc2f570ba6c934c126c93cc268e9969d63`.

All 307 nonoverlapping incoming files in the preservation check were verified
byte-identical to main. The two adjacent test adaptations were reviewed separately.
Seven incoming raw evidence files retain their original whitespace reports;
their actual bytes were preserved. Earlier HOST ZIPs, bundles and machine receipts
are unchanged. Workflows match accepted main; no extra workflow or allocation is
introduced by this resolution. The report and these retention files are added
after capture and do not claim another execution.

Fresh macOS Debug/Release, native executable/console and archive qualification,
differential execution, full lint, full applicable sanitizers and regression
acceptance remain open. Resolving the merge conflicts leaves PR #81 draft and
unmerged until those production gates are satisfied.

## Subsequent PATCH.1 main reconciliation

Main advanced to `ceed7fee20c645d8aeece248975974538b4447d6` (PATCH.1 / PR #88)
after the tested BUILD/HOST reconciliation was published. This follow-up merge
retains its binary-transformation specification and standalone research/evidence
unchanged. The sole conflict is the documentation index; both the HOST contracts
and binary-transformation links are retained. The automatically combined design
and program architecture paragraphs preserve their separate ownership boundaries.

The compiler, runtime, CLI, CMake/build configuration, test/workflow sources and
shared qualification registry remain byte-identical to tested producer
`668562a195a8fafc7aa23ca24cbf865003cef59a`. The prior local executions remain
attributed to that exact producer. This documentation/research integration adds
no production behavior or new execution claim; its checks cover file preservation,
links, conflict resolution and unchanged implementation/observer identities.
Native production qualification remains outstanding.

The [preservation receipt](host1a/merge-ceed7fe-validation.json) records the exact
parents and checks: all 136 incoming specification/research files match main's
bytes and modes, all 761 tracked files outside `docs/` match the tested producer,
and all 344 relative file links across the relevant documents resolve. The three
combined architecture/index files retain both parents' applicable content. No
PATCH model or research reproduction was rerun for this documentation merge.
