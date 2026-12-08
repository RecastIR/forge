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

HOST.1a implementation and qualification are in progress. New captures must
identify the actual corrected source, commands, tools and configuration. The
historical run above cannot fill any corrected-source requirement. Required
native macOS Debug/Release, native integration, differential execution, full
applicable sanitizer, lint and regression gates remain outstanding until their
own records establish completion. PR #81 remains a draft until its production
qualification requirements are satisfied.
