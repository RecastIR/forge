# HOST.1 cross-host qualification contract and handoff

This is the bounded implementation plan required by
[HOST.1](../host-architecture.md). It selects concrete existing subjects and
observers for HOST.2c/3. It is not a result ledger and does not qualify a new
instruction, native host or Windows execution. The adopted
[CPU qualification contract](../instruction-qualification.md) remains the
authority for claims, associations, required configurations and evidence.

## Subject, paths and denominator

For one materialized guest input, all paths use the **same exact PE bytes**:

| Path | Program and execution host | Required provenance |
| --- | --- | --- |
| R | Original Windows x64 PE, natively on Windows x64 | Validated PE digest/length; original entry/loader configuration; independent reference producer, inputs, actual Windows build/architecture and completion observer. |
| W | Forge recovery/lifting of that PE, native Windows x64 output, executing on Windows x64 | Guest-input identity, compiler producer, resolved Windows profile, IR and object lineage, runtime/startup/provider identities and actual execution environment. |
| D | Forge recovery/lifting of that PE, native macOS ARM64 output, executing on macOS ARM64 | Same guest-input identity and shared guest contracts, distinct Darwin target, native products/runtime/startup and execution environment. |

Matching source separately compiled for R/W/D is useful mechanism evidence but
does not satisfy this subject contract. Whole-process cases require original
PE entry and loader behavior. A function specimen is separately identified and
cannot stand in for process startup or retirement.

For each enabled case declare R plus W/D with baseline IR and `default<O2>` IR
before execution. Record native code-generation optimization separately; the
current baseline and optimized production modes use their corresponding llc
settings. This is five runs per input when there is one R configuration and two
translated configurations for each host. Debug/Release/sanitizer runtime
configurations expand the declared denominator when required by the owning
claim; they are not inferred from whichever receipts happened to arrive.

Run R independently of recovery, translation, linking or execution success in
either target. Shared input preparation may precede the arms only after its
identity is fixed and independently validated. Failed, timed-out, skipped,
blocked, missing, duplicate and unexpected entries remain distinguishable.
Unimplemented W in HOST.1 is **blocked**, not a successful rejection of the
intended Windows execution claim. A separately declared unavailable-target
negative test can pass its refusal predicate.

## Exact source inventory and guest-input binding

The following files are pinned at
integrated main `7cfd438fa77baa7feff14261b03a206b8738ffe5`. The original production
comparison remains `800a1d745473c676c4ab978b728bf84ac67e60b2`; the newer fixture
and observer base includes accepted CI.4/process-exit changes. These source
identities select the subjects and existing producer recipe. They are not
substituted for generated PE identity.

| File | SHA-256 at the integrated source baseline |
| --- | --- |
| `tests/fixtures/generate.py` | `9ab4a5161975d4a34c9ccc66c5a2678a04af801fd8cbda58da9962a95f8389c6` |
| `tests/differential/reference/executable-inputs.txt` | `b0c5ab7198b37e5273a8318b8f33e8cb61c15d513a32e41c447688284daee5ea` |
| `tests/differential/reference/virtual-query-inputs.txt` | `3803ec60dec2f8610327b37c2a710de35d8e684eba092066ff16385a4dac3f72` |
| `tests/differential/reference/termination/inputs.txt` | `23032285166c598a46ba01e382b4168759becdce58858218c611161b4092e072` |
| `tests/differential/reference/lifecycle.py` | `8c6f8115bc22c61f421a125c2f1a1db45561022fab1ba21d4669f4231df42e75` |
| `tests/differential/reference/lifecycle_windows.py` | `e371eee47b8b624a97eec13ba8ff0769c57691fa4081db576d79d280de0844f7` |
| `tests/differential/reference/capture.c` | `538e09ae2d93c9e7ac84c52810924dc5622d41e2eedd1af5fcd6c2f4690d636d` |
| `tests/integration/pe_layout.py` | `8f37dbc133c897dfaa49a10f60bd996a764ac41f1142c075f227165ad22b8a4c` |
| `tests/integration/test_reference_entry.py` | `b65572def676ac1c937aada759c96e90c4f322bc6e0cc329c8550bca322ec25a` |
| `tests/fixtures/hello.s` | `88d1991a8bf44e12a5c1da486cfdb1938a266d35bbe0c1ec33161b4f92d72148` |
| `tests/fixtures/executable-import-thunk.s` | `c254503dea13eb67290540418c14c4bc29e018cbd71114cda19c36c6e1e5a780` |
| `tests/fixtures/executable-call.s` | `7a904578edf53745150481e444b59b789a05f397350808a1b36b16cc4a3a41f5` |
| `tests/fixtures/executable-data.s` | `0e0b34d086224a651d1f9552553b8e943cdc554fdbb0063e3b7bbeef593d251b` |
| `tests/fixtures/executable-dynamic-tls.s` | `735d8456893086a37c400538c92457a10c87afc00166ce2924a6974f6636e75e` |
| `tests/differential/manifests/memory_overlap.json` | `e03ca2912a0b882e5e4e2d86a43bea24898debcd56fd59733fe1a1af1ea12229` |
| `tests/differential/fixtures/arithmetic/integer_cases.S` | `6db6182dff145e022c2aac6114f488b896270bb810bbcd291facb90413157566` |
| `tests/differential/fixtures/arithmetic/integer_driver.c` | `b611eec69c9b8030493ef5dbe72a1c893bc0154ca3b0838d0c962f50ba0c8f4f` |
| `tests/differential/cases.json` | `3d0d25bce2bd03d8c0133a7e534c1484a37d36d3ebdb1fd75037dffcaef18be9` |
| `tests/differential/qualification-associations.json` | `bed0fabc27a57b83962f2e3f383092226872d5b56f2dc709410ad32af429bb64` |

The association-file digest identifies the integrated review base's accepted
contracts. HOST.1's subsequent `.v5` identity transitions are recorded in the
existing qualification baseline; a final execution capture must bind the actual
accepted association version used by that producer.

The five assembly whole-process fixtures use the existing SDK-free
`tests/fixtures/generate.py` recipes: `llvm-mc` for
`x86_64-pc-windows-msvc`, AMD64 import libraries, `lld-link`, console subsystem,
and timestamp zero. For executables listed in the three Windows reference input
lists, the accepted generator selects `forge_process_entry`: it calls the
program's declared entry, moves its returned low DWORD into the guest Win64
argument register, and calls imported `ExitProcess`. Other fixtures retain
their declared entry. Among the subjects below, `hello.exe` and
`executable-dynamic-tls.exe` are listed; `executable-import-thunk.exe`,
`executable-call.exe` and `executable-data.exe` are not. The actual invocation,
wrapper/import metadata and tool binaries must be retained because a
deterministic timestamp does not make different recipes or LLVM/linker versions
interchangeable. Every R/W/D arm executes the same resulting PE, including any
entry wrapper; there is no reference-only patch.

The executable corpus is generated. The [HOST.1 local capture](host-portability/host1-validation.md#retained-inputs-and-replay)
now retains the five whole-process candidate PEs with exact SHA-256, lengths,
tool/configuration identities and matching Debug/Release bytes. It supplies no
native R/W/D execution. The separate `memory/overlap` differential supplement
remains a downstream materialization gate.

Before R/W/D execution, its owner must select the retained exact PE or a reviewed
new materialization and bind emitted/imported entry metadata, the complete
producer/tool identity and fixture recipe. Every arm must verify that same
subject identity; a generated PE from another build cannot be silently
substituted. Changes to a pinned source, recipe or observer require a reviewed
contract transition through its existing owner.

## Initial workload contracts

The first two rows terminate explicitly and provide a small initial integrated
slice. The accepted CI.4 generator also makes the dynamic-TLS row terminate
through its PE entry wrapper. The call/data rows retain raw-entry-return recipes
and require the per-fixture gate below. None of the rows certifies every
instruction it happens to execute.

| Subject and existing owner | Initialization and dependencies | Required observations and comparison | Completion and negative controls |
| --- | --- | --- | --- |
| `hello.exe`; [fixture](../../tests/fixtures/hello.s), existing `test_hello` in [executable integration](../../tests/integration/test_executable.py) | Fresh managed occurrence; loader-selected original PE entry; available controlled stdout; zero-valued overlapped argument. Providers: `GetStdHandle`, `WriteFile`, `ExitProcess`. | Exact stdout bytes `Hello from Windows!\n`, empty stderr and guest exit 0. Guest branches witness TRUE and exact DWORD count. Observe no continued execution after exit, and output-resource retirement/EOF. Native handle numbers are excluded as opaque identities; guest bytes/count/error behavior is not normalized. | Explicit guest `ExitProcess`; R must terminate. Missing output source, broken/finite pipe and target failure controls are separately declared cases with independent expected behavior, never alternate successful baselines. |
| `executable-import-thunk.exe`; [fixture](../../tests/fixtures/executable-import-thunk.s), existing executable import/terminal integration | Fresh process/primary invocation, original entry, declared `SetLastError`, `GetLastError`, `ExitProcess` imports. No output resource requirement. | Exact full guest DWORD 42 and terminal kind; empty stdout/stderr. The result witnesses guest last-error round trip through ordinary import thunks. Native host last-error perturbations must not overwrite the guest cell. | Explicit `ExitProcess`; forbidden `ud2` continuation must remain unreachable. Deliberately wrong terminal result, failed translation and invalid native artifact controls must be distinguished. |
| `executable-call.exe`; [fixture](../../tests/fixtures/executable-call.s), existing executable/core-contract integration | Fresh process, original PE entry (deliberately not the first function), current guest Win64 stack/home-space contract. No imported provider in the current recipe. | Exact returned guest value 42; entry selection, direct callee and checked return path. Existing outcome is a scalar/control projection, not a complete native or guest nonvolatile-register certificate. | Raw PE-entry return remains outside CI.4's selected reference list: the owner must review a terminating process-entry recipe and bind the resulting exact PE before claiming whole-process R/W/D completion. Wrong selected entry, damaged return contract and terminal-before-continuation controls stay explicit negatives. |
| `executable-data.exe`; [fixture](../../tests/fixtures/executable-data.s), existing shared-writable-data/process integration | Fresh occurrence for each reset; initialized counter 40 and BSS zero value beyond 4 KiB zero-fill extent. No imported provider in the current recipe. | Exact first returned value 42. Shared compiler image-plan contract must preserve initialization, zero tail and guest permission/access behavior. Two distinct process occurrences must each produce the first-run result; do not reuse mutated storage for a supposedly fresh case. | Raw entry return has the same terminating-recipe gate as the call row. Corrupt initialized data/zero-fill and occurrence-sharing mutation controls must be detected. Native section size alone is not a memory-semantics result. |
| `executable-dynamic-tls.exe`; [fixture](../../tests/fixtures/executable-dynamic-tls.s), existing `test_dynamic_tls` and Windows dynamic-TLS reference producer | Fresh managed primary thread; guest TLS starts with no allocated slots. Providers: `TlsAlloc/Free/SetValue/GetValue`, `SetLastError/GetLastError`, `malloc/free`, `_initterm`, and the generator wrapper's `ExitProcess`; existing admitted initializer callback. | Exact guest DWORD 42 from the body return through the process-entry wrapper versus fixture failure 1, empty streams. In-fixture witnesses cover distinct slots, high-DWORD index truncation, pointer-bit values, zero/replacement state, last-error behavior, nested callback visibility, heap contents after slot release, stack and selected nonvolatile sentinels. These are bounded projections, not a general context snapshot. | The accepted CI.4 recipe calls `ExitProcess` after the body returns. Require the lifecycle observer's process-exit, stream-drain and status evidence; a body return alone remains insufficient. Wrong slot/error state, callback suppression, premature heap release and changed preserved sentinel controls. Retain the native register-import variant as a separately declared expansion when needed. |
| `memory/overlap`, `stack_overlap.exe`; [manifest](../../tests/differential/manifests/memory_overlap.json), [case inventory](../../tests/differential/cases.json) and existing CPU associations | Separate **function-level supplement**, existing `i64(i64,i64)` entry and decimal-pair inputs from the pinned manifest. Initialize the admitted stack slot exactly as the source function specifies. No runtime provider. | Exact seven manifest return projections: `0`, `16776961`, `4286579071`, `129`, `4294967548`, `6861063`, `33552128`. The associated CPU observation is returned slot bytes; it does not observe the complete write set, native store occurrences, untouched memory, faults or partial commits. | R must use the same PE/export and a reviewed caller/observer contract. Function completion is not whole-process startup evidence. Stale-image, wrong argument order, changed expected projection and omitted case controls must fail. |

The current CPU association file remains the owner of the memory projection's
obligations and exclusions. The integrated whole-process rows remain owned by
their existing runtime/executable suites until an explicit CPU form/sequence
claim associates them. A HOST case name cannot create a qualified CPU form.

## Architectural observations and definedness

The current workload projections deliberately have limited visibility. Record
both their positive assertions and the obligations they do not observe.

| Observation | Contract and required observer |
| --- | --- |
| Integer and completion values | Compare exact declared-width bits and result kind. Preserve the full guest result internally. Ordinary Darwin OS process status exposes only eight bits; it cannot prove DWORD equality for values above 255. |
| Preserved GPRs and flags | Use accepted CPU guest-state/projection observers at the declared boundary. Do not compare native x64/ARM64 registers, whose values are compiler temporaries. Flag definedness follows the selected guest input/form, not the agreement of two translated paths. |
| Memory and reset | Identify observed guest bytes by image/allocation identity and offset, preserve aliases and untouched sentinels where the claim requires them, and reset all state declared by that case. Repeated execution of a mutable occurrence is not a fresh run. |
| Guest errors and provider state | Compare only guest-defined last-error/errno/return behavior. Retain raw native categories/codes as diagnostics, not as the guest equality criterion. Slot/resource identity comparisons preserve relationships rather than numeric OS handles. |
| Control and callbacks | Observe the required continuation and forbidden post-terminal effects, callback origin/count, protected return behavior and settlement. Equal scalar output alone does not establish all of these. |
| Native ABI | Independently compare target-compiled header layout against emitted IR, then execute native caller/callee tests for register/stack arguments, alignment, native nonvolatile preservation, results and helper linkage. Compile-time layout alone cannot observe native calls. |

No generic newline, pointer, flag or error normalization is permitted. Any
allowed exclusion must be declared before results and retain raw data. Native
ASLR addresses can be represented as stable allocation-plus-offset only where
the observer independently validates the mapping and relationships. Undefined
guest effects may be excluded only by their architectural/input contract.

## Completion and observer prerequisites

The integrated baseline supplies the accepted [CI.4 lifecycle collector and
reference process-exit fix](reference-process-reliability.md). The first Windows
integration must use those contracts, retain the actual fixture recipe, and
avoid interpreting matching stdout followed by timeout as success.

1. Preserve the CI.4 separation of process exit, stream EOF, status collection,
   descendant cleanup and capture publication. Its selected entry wrappers are
   already present for hello/dynamic-TLS. The call/data rows remain outside the
   reference lists: their owner must review a terminating entry recipe and
   materialize one exact shared PE before whole-process R/W/D qualification.
   Until then the corresponding R completion claim is blocked or failed
   according to the actual receipt. Returning from a raw entry is not process
   exit, and the Darwin exit mask is not a Windows DWORD observer.
2. Consume accepted CPU.3c independent-reference/reset/architectural observers
   for claims that require them. A raw full-state observer is not created merely
   by selecting a Windows target.
3. Add a reviewed structured observation channel for full completion values
   `0`, `42`, `255`, `256` and high-bit DWORDs. Preserve the original case and
   record exact derived fixture bytes/observer identities. Compare full guest
   values separately from OS exit-interface projections.
4. Retain resource release/EOF evidence after terminal outcomes, registration
   failures and ready-process destruction. Check the owning host originals are
   still valid and every acquired duplicate is released exactly once.

These are downstream acceptance gates rather than revisions to current fixture
expectations. HOST.1 changes no existing expected output, form, admission or
projection. Its [ordinary observation identity transitions](../host-architecture.md#existing-evidence-contracts)
bind changed build/diagnostic consumers through `.v5` records, retain all accepted
`.v1`–`.v4` records unchanged and require fresh current execution. Those review records cannot make
an unexecuted target pass.

## Required negative controls

| Boundary | Control and required outcome |
| --- | --- |
| Target resolution | Unavailable Windows/other native profile, incompatible ABI, invalid feature/deployment setting, and contradictory guest mode/machine reject before IR/product publication. Default and explicit current profile agree. |
| Module identity | Change only triple or layout on emitted IR; native publication rejects the disagreement rather than retargeting the module. |
| ABI oracle | Alter one consumed offset, pointer width/alignment, aggregate alignment or helper signature; compilation/admission fails before output. The target-compiled observer must be independent of the LLVM mirror it checks. |
| Native artifacts | Supply wrong-machine/format runtime or startup, incompatible metadata/layout, missing required tool, invalid object/link output or an input/output/archive alias; retain old output and clean staging. |
| Independent execution | Deliberately fail W translation and later D translation in separate controls. R still builds/runs and the other target retains its actual stages/outcome. |
| Observation sensitivity | Inject a wrong defined return/memory/state effect and a forbidden continuation; the relevant comparator detects the mismatch. Mutations are diagnostic derivatives with their own identities, not replacements for the original corpus. |
| Completeness/provenance | Remove, duplicate or substitute a required arm/configuration/guest PE, use a stale observer or different runtime identity, and forge a later-stage success after a failed prerequisite; existing evidence validation refuses qualification. |
| Lifecycle | Timeout with partial output, inherited live output pipe, startup failure and cleanup failure retain distinct observations; a matching prefix is never complete success. |

## Evidence and ownership handoff

HOST.1 adds no second authoritative instruction ledger. Reuse current case
manifests, association contracts, raw producer captures, historical applicability
rules and the required regression gate. Bind evidence to the actual baseline,
producer tree, input/observer/comparison contracts, resolved target and native
runtime/startup artifacts. Record actual execution OS/architecture and exact
tool versions/arguments, including IR versus native code-generation settings.

The target-specific product validation extends through an explicitly versioned
producer contract. Existing historical Mach-O receipts retain their original
validator and cannot be retagged as Windows evidence. A cryptographic digest
binds bytes; it does not attest correct native execution or a complete observer.

HOST.2a supplies Windows native products, artifact/ABI/startup witnesses and
compatible tool/runtime identities. HOST.2b supplies actual Windows resource,
wait and ordinary-storage results. HOST.2c integrates the selected exact PE
subjects. HOST.3 declares and completes the R/W/D matrix, including failure
controls, attaches observations to the existing owners, and measures the
additional CI cost without silently changing the production runner allocation.

Current Darwin Debug/Release, native integration/differential and ASan/UBSan
results remain separate required HOST.1 preservation evidence. Portable
mechanism checks, cross-generated IR/objects and source audit results are
reported with their actual scope and cannot fill a missing native stage.
