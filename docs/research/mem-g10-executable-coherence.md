# MEM.G10 — Executable-content immutability and compiled-code coherence

**Historical status before INT.2: MEM.G10a implementation corrected; production qualification outstanding.**
**INT.2 evidence addendum:** the corrected integrated baseline wait is now
discharged for the inspected immutable-executable admission profile by existing
run [48412475259](https://github.com/RecastIR/forge/actions/runs/48412475259) at
`9f292d082051d93e8e5ef4d34335fce8ecc363fc`. CI.4c run
[48413697546](https://github.com/RecastIR/forge/actions/runs/48413697546) supplies
separately produced observations at its exact tested merge; source applicability
and exact-main hosted acceptance remain distinct. The
[INT.2 reconciliation](architecture-integration/int2/qualification-reconciliation.md)
records the actual inventories, producers, instrumentation, current-main cutoff
and limitations. This is no claim of executable mutation, uncontrolled physical
alias safety, future application support or a new native run. All original
observations and earlier status chronology below remain unchanged.

**INT.2b acceptance addendum, December 9, 2026 (EST):** the
[scoped architectural approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
finalizes the corresponding owner contracts, including the D09 reporting
distinctions. It supplies no new native observation, current-source
requalification or admission expansion. The
[publication-status addendum](architecture-integration/int2/qualification-reconciliation.md#int2b-publication-status-addendum)
keeps main and each PR's exact producer and publication result separate.
All original MEM.G10 observations, evidence packages, producer identities and
the earlier addendum above retain their historical meaning.

The authoritative contract is
[Executable-content stability](../guest-memory-architecture.md#executable-content-stability-contract).
Sections 1–8 retain the original MEM.G10 observations and their limitations; they
are historical, not qualification of MEM.G10a. [Section 9](#9-memg10a-correction)
records the correction and its initial reconciliation. [Section 11](#11-latest-main-reconciliation-and-release-gate)
records the later accepted CPU.3f integration and current qualification disposition. Source
observations of the original behaviour refer to Forge `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b).
Results of the corrected behaviour were observed on the MEM.G10 change itself, on
macOS ARM64 with the `dev` preset. They are not a qualification of later revisions.
[Evidence revision policy](evidence-revisions.md)

## 1. Defect

Gap G10: only PE-entry executables rejected writable executable sections, through the
whole-image `validateExecutableSections` check that runs after recovery. Function lifts
(`forge lift --rva`) and embedded process artifacts (`--emit-process`) translated the file
snapshot of code in a writable executable section. The runtime had no rule that kept guest
writes away from executable bytes.

Silent stale-code execution was not reachable through compiler-produced artifacts. The image
planner gives a section that is both writable and executable no row, so a guest read or write
of those bytes faults as unmapped. The defect was therefore two admission errors:

- **Compile time.** Lift and process-artifact emission succeeded for compiled code whose bytes
  the image declares writable. The output depended on content the image does not promise to
  keep.
- **Runtime.** A host could register a row that is both writable and executable, or a writable
  row over the native bytes of an executable row. A guest write then changed the bytes behind
  an executable view.

## 2. Baseline reproduction

The new tests and a runtime probe were run against the unmodified sources (test sources
and fixture added, production sources at the baseline).

**Compile time.** `tests/integration/test_functions.py WritableCode` with the `.wcode` section
of the new `writable-code` fixture marked writable (`IMAGE_SCN_MEM_WRITE`):

| Path | Baseline result |
| --- | --- |
| Selected root in `.wcode` | Lift succeeded (exit 0) |
| Recorded direct callee | Lift succeeded |
| LEA register-call target | Lift succeeded |
| Guarded read-only-cell register-call target | Lift succeeded |
| Inferred leaf | Lift succeeded |
| Tail-jump target | Already rejected: `LIFT_UNSUPPORTED_CONTROL_FLOW`, "tail jump requires immutable target code" |
| Root in `.text` with `.text` writable | Lift succeeded |

Positive controls passed at baseline: every root lifts from the unmodified fixture, the
inspection report places every inventory function in the `r-x` `.wcode` section, an
unrelated writable data section does not restrict lifting, and relocation overlap keeps `ENTRY_RELOCATION_OVERLAP`.
The run ended `FAILED (failures=7)`: five inventory paths, the inventory-equality assertion
and the writable `.text` root.

**Runtime.** `tests/unit/runtime_memory.cpp` failed at its first new assertion:
`forge_rt_register_image(instance.get(), &mixed) == FORGE_RT_INVALID_ARGUMENT` (a W|X row was
accepted). A standalone probe against `forge_runtime` recorded the effect:

| Probe | Baseline | Corrected |
| --- | --- | --- |
| Register one row with READ\|WRITE\|EXECUTE over `mov eax, imm` bytes | `FORGE_RT_OK` | `FORGE_RT_INVALID_ARGUMENT` |
| Guest write of 42 to that row's first byte; first code byte afterwards (was `0xb8`) | Write `FORGE_RT_OK`; byte 42 | Not registered; byte `0xb8` |
| Register RX image, then an RW image over the same native bytes | Both `FORGE_RT_OK` | Second: `FORGE_RT_MAPPING_CONFLICT` |
| Guest write through the RW alias; byte behind the RX view | Write `FORGE_RT_OK`; byte 42 | Not registered; byte `0xb8` |

## 3. Admission-path inventory

Owners follow the [runtime boundaries](../runtime-architecture.md#runtime-component-boundaries)
and the MEM contract: REC is compiler recovery, MEM is the runtime address space.

| Mode × path | Previous | Corrected | Owner and location | Test | Result | Limitation |
| --- | --- | --- | --- | --- | --- | --- |
| Function lift and process artifact: selected root | Admitted | `ENTRY_WRITABLE_CODE`, no output written | REC `validateFunction`, `lift/recovery.cpp` | `WritableCode.test_writable_code_is_rejected_on_every_path` (`selected_root`), `test_writable_root_section_rejects_the_root`, `GuestProcess.test_writable_code_is_not_emitted` | Pass | — |
| Recorded direct callee | Admitted | `LIFT_UNSUPPORTED_CONTROL_FLOW` at the call site, target recorded | REC `validateFunction` through `validateCallee` | `direct_callee` subtest, `test_writable_code_is_not_emitted` | Pass | — |
| LEA register-call target | Admitted | Same as callee | REC `validateFunction` | `lea_register_target` subtest | Pass | — |
| Guarded read-only-cell register-call target | Admitted | Same as callee | REC `validateFunction` | `cell_register_target` subtest | Pass | — |
| Inferred leaf and leaf-return probe | Admitted | `LIFT_UNSUPPORTED_CONTROL_FLOW`, "inferred leaf requires immutable executable bytes" | REC `LeafRecovery::window`, `lift/leaf_recovery.cpp` | `inferred_leaf` subtest, `test_writable_code_is_not_emitted` | Pass | — |
| Tail-jump target | Rejected (`immutable()`) | Unchanged | REC `validateCallee` | `tail_target` subtest | Pass | — |
| Bounded-table targets, initializer and termination callbacks, import thunks, jump-table dispatch | Rejected (`immutable()`) | Unchanged. Recorded callback targets also pass through `validateFunction`. | REC, `lift/recovery.cpp`, `lift/jump_table.cpp` | Existing suites only | Pass (existing) | No new writable-section regression case. Their reference fixtures keep targets in `.text` beside roots, and this change does not edit reference fixtures. |
| Caller-side gates: IAT tail jump, import-thunk proof and register call in writable caller code | `LIFT_UNSUPPORTED_CONTROL_FLOW`, "mutable" | `ENTRY_WRITABLE_CODE` for the root. Every caller is a root, callee or leaf, so its own admission now rejects first. The caller-side gates stay as defence in depth. | REC | `guest_imports` `test_direct_iat_tail_boundaries`, `test_direct_import_thunk_proofs`; `guest_indirect` `test_validation_and_stability` | Pass (expectations updated for the new precedence) | Diagnostic code changes for these images. |
| PE-entry: recovered code in a writable executable section | `EXECUTABLE_UNSUPPORTED_STARTUP` | `ENTRY_WRITABLE_CODE` for the entry (region diagnostic first) | REC, then `validateExecutableSections`, `pe/pe.cpp` | `Readiness.test_writable_executable_sections` | Pass | Diagnostic code changes for this case. |
| PE-entry: unused writable executable section | `EXECUTABLE_UNSUPPORTED_STARTUP` (untested) | Unchanged, now tested | `validateExecutableSections` | `Readiness.test_writable_executable_sections` | Pass | — |
| Function modes: unrelated writable executable section | Admitted | Admitted. No compiled code depends on it, and the image plan gives it no row. | `image_memory.cpp` | `test_writable_code_does_not_restrict_other_code_or_data` | Pass | Region-specific policy, by decision. |
| Ordinary writable data beside code | Admitted | Admitted | — | `test_writable_code_does_not_restrict_other_code_or_data`, `write_data` root | Pass | — |
| Differential oracle expectation | No writable-code restriction | `SelectedFunction.writable_code` from independent section permissions, after DLL and relocation, before size | `tests/differential/lift_diagnostics.py`, `differential.py` | `test_differential.py` `test_writable_code_entry_diagnostic`, permission subtests | Pass | Leaf windows are not classified by the oracle. |
| Host `forge_rt_register_image` / `forge_rt_enter`: W\|X row | Accepted | `FORGE_RT_INVALID_ARGUMENT`, nothing claimed | MEM `validImage`, `core/address_space.cpp` | `runtime_memory.cpp` `testExecutableContent` | Pass | — |
| Host: executable and writable rows over the same native bytes in one descriptor | Accepted | `FORGE_RT_INVALID_ARGUMENT` | MEM `AddressSpace::admit` | `testExecutableContent`, `runtime_page_state.cpp` `checkExecutableAliases` | Pass | — |
| Host: writable image, heap or stack over bytes of a live executable view, and the reverse | Accepted | `FORGE_RT_MAPPING_CONFLICT`, records unchanged | MEM `AddressSpace::admit` | `checkExecutableAliases` (whole, partial and single-byte overlap; adjacent accepted), `testExecutableContent` (stack lent over code) | Pass | Instances are independent. Cross-instance aliasing stays a host contract. |
| Process artifact: executable row over a per-process writable copy | Accepted | `FORGE_RT_INVALID_ARGUMENT` | MEM `ProcessImage::bindRegions`, `core/process.cpp` | `runtime_process.cpp` `checkRegistration` | Pass | — |
| Process artifact: W\|X row | Accepted | `FORGE_RT_INVALID_ARGUMENT` | MEM `validImage` | `checkRegistration` | Pass | — |
| Guest write to an executable view (`forge_rt_write_guest`, scalar resolver, checked copies, service outputs) | Permission fault | Unchanged, now asserted with bytes unchanged | MEM view ceilings | `testExecutableContent` | Pass | — |
| `VirtualProtect` | Only exact read-write data sections | Unchanged | Win32 over MEM page state | Existing suites | Pass (existing) | — |
| TLS callbacks, SEH handlers | Not lifted in function modes; PE-entry rejects | Unchanged | REC, PE-entry startup | Existing suites | Pass (existing) | — |

## 4. Loaded-content coherence

The bytes Forge translates must be the bytes the guest would execute after loading. No new
code was needed:

- Admission rejects a root, callee or leaf whose extent overlaps a base relocation
  (`ENTRY_RELOCATION_OVERLAP`, or `LIFT_UNSUPPORTED_CONTROL_FLOW` for callees). The writable
  check runs after it, so existing relocation diagnostics keep their precedence
  (`test_unsupported_relocation_keeps_its_diagnostic`).
- Forge applies no other loader write to code: imports bind through data cells, and TLS and
  startup writes target data sections.
- Code read as data uses relocated image bytes, and only of immutable sections.

So the translated snapshot equals the loaded content at every guest base the artifact admits.

## 5. Compatibility

No structure, ABI or artifact version changed. At baseline the image planner emitted
executable rows only over non-writable template backing (`emitProcess` and the checked-row
plan in `image_memory.cpp`), so every artifact Forge produced still registers. The existing
`checkExecuteBoundary` unit case had aliased one backing as both RW and RX to test the
execute boundary. It now uses separate backings for that assertion, and the aliased form
moved to `checkExecutableAliases` as a rejected case. Hand-built descriptors that violate the
rules are rejected for every version.

## 6. Effects on other owners

- **CPU qualification.** The differential oracle (`lift_diagnostics.py`, `differential.py`) gains the
  `ENTRY_WRITABLE_CODE` catalogue entry and a writable-code entry restriction. Every active ordinary
  observation contract binds both files, so each of the thirteen is retained unchanged and gains one
  successor that binds the new observer sources. Its case, observations, inputs, manifest,
  definitions, comparison policy, scope and limitations are unchanged. The eighteen affected form
  contracts and the thirteen observation contracts each have one recorded transition in
  `qualification-baseline.json`. The transitions record review, not fresh execution. They need
  code-owner review, and the hosted gate must still supply fresh evidence.
- **BUILD evidence.** No change. The hermetic BUILD checks read frozen source fixtures, not the
  current `diagnostics.def`. A future BUILD capture of a compiler with this change needs its own
  reviewed source contract, as for any compiler change after BUILD.1a.

## 7. Validation

Commands ran from the repository root on macOS ARM64 with the pinned LLVM 23.1.5 tools, after
merging `main` at `bcf919a`.

| Command | Result |
| --- | --- |
| `make format-check` | Passed |
| `make lint` | Passed. `AddressSpace::admit` now exceeds the 80-line function-size advisory (86 lines): the alias check must run at this one publication boundary before any claim. |
| `ctest --preset dev -C Debug` | 72 of 74 passed. `build_provisioning` skipped by its own guard (exit 77). `compilation_scalability_summary` failed: see below. |
| `make test PRESET=release CONFIG=Release` | Same as Debug |
| `make sanitize` (ASan and UBSan on Forge's native targets) | Same as Debug; `compilation_scalability_summary` timed out at 30 s |

`compilation_scalability_summary` fails in the local sandbox, and fails identically on unmodified
`main` `bcf919a`. Ten BUILD.0c process-cleanup tests cannot signal a process group
(`SIGKILL process group: Operation not permitted`). The other 232 tests in that suite pass. This
change does not touch BUILD sources. Windows reference execution and the hosted `regression-gate`
were not run locally. They run in CI.

## 8. PATCH.2 handoff

See the [contract](../guest-memory-architecture.md#executable-content-stability-contract).
PATCH.2 compiles a validated derived snapshot. Its derived code is admitted by the same
recovery and registration rules as an original image, so PATCH.2 needs no write check of its
own. It must keep derived code in non-writable executable sections, bind BUILD identities to
the derived snapshot and introduce no runtime code mutation.

## 9. MEM.G10a correction

MEM.G10a continues reviewed PR head `9b929a77ccfb188379aaa5b3058c0a03a50f877a`
and initially reconciled accepted main `b06c66cd9e666cdee283a2a3d5b68b6f16344db0`, including
MEM.2b.1, EXEC.2b.2, CONC.2a, REC.1a and the intervening CPU/BUILD contracts.
The three corrections share the existing REC, MEM and qualification owners.
There is no new execution mode, public ABI, backing authority or evidence ledger.

### F1: admission reproduction and immutable backing

The bounded [probe](mem-g10-executable-coherence/backing_probe.cpp) links unchanged
against each revision's own runtime and headers. Its
[baseline observations](mem-g10-executable-coherence/baseline-backing.jsonl)
come from the exact reviewed PR. The corrected observations and command/source
identities are retained alongside them in the validation capture. These are
admission-contract observations; no stale-code execution defect is claimed.
All seven probes request an RX row and publish **no existing writable view**.

| Case | Backing kind / owner | Writable claim | Reviewed result | Corrected result | Stability contract |
| --- | --- | --- | --- | --- | --- |
| Borrowed executable row | External borrowed storage / host | Null | Accept | Accept | Explicit host immutable-backing guarantee for the complete borrow |
| Borrowed executable row with mutable claim | External borrowed storage / host | Non-null | Accept; claim acquired | `FORGE_RT_INVALID_ARGUMENT` | A writable-backing representation cannot establish immutable code |
| Internal immutable template | `ImageTemplate` / `Artifact` | Null | Accept | Accept | Internal source and row must agree with immutable artifact ownership |
| Internal mutable template | `ImageTemplate` / `Occurrence` | Non-null | Accept; claim acquired | `FORGE_RT_INTERNAL_ERROR` | An internal owner contradicts its executable backing invariant |
| Internal mutable template, no published writable alias | `ImageTemplate` / `Occurrence` | Null | Accept | `FORGE_RT_INTERNAL_ERROR` | Neither an absent claim nor an absent writable view changes the source owner |
| Managed immutable template | Artifact `immutableBytes`, borrowed | Null | Accept; ready | Accept; ready | Managed registration uses the same immutable source model |
| Managed mutable per-process copy | Occurrence-owned copy | Internal mutable claim | `FORGE_RT_INVALID_ARGUMENT`; created | Same | Existing external artifact validation refuses mutable executable backing |

`AddressSpace::admit` rejects an executable borrowed host row with a writable
claim. `validLayout` also validates each internal executable row against the
source's kind, owner, claim and backing-relative extent. Only `ImageTemplate` /
`Artifact` / null claim establishes the current internal immutable representation.
A malformed internal owner keeps `FORGE_RT_INTERNAL_ERROR`, including a missing
layout with an executable claim. `ProcessImage::bindRegions` preserves the
caller-facing invalid-argument classification for incompatible artifact templates.

These checks precede claim acquisition, record preparation/publication,
commitment charging, stack publication and visible execution admission. The
existing shared path covers explicit `forge_rt_register_image`, `forge_rt_enter`
including lazy registration, internal layouts and managed registration. Already
attached images rely on their previously validated, immutable descriptor borrow.
Changing a live descriptor violates that borrow; it is not a supported admission
update. Managed artifact versions 1–8 have explicit paired rejection and corrected
same-process retry controls. No version or layout size changes.

Backing ownership, backing kind, source extent, writable claim, view ceiling,
effective page protection and lifetime remain separate facts. Ordinary writable
data and read-only non-executable views of mutable backing retain their supported
claims. RX page permissions do not make mutable content immutable.

The page-state `Image` helper now names immutable backing indices explicitly.
`checkExecuteBoundary` still proves that ordinary data can be realized beside an
executable region without changing execution eligibility. The separate mutable
backing negative controls cannot pass through the immutable helper accidentally.

The existing native-range alias exclusion is complementary. The controls retain
identical, partial and single-byte overlaps; both publication orders; conflicting
rows in one request; conflicts with a live view; lent stacks; and accepted adjacent
storage. Malformed same-request aliases return invalid argument, while conflicts
with already live storage return mapping conflict. Internal snapshots compare
allocation/backing/view identities and fields, source claims, page runs and
realized pages, commitment and bytes. Borrowed rejection also preserves nonzero
claim values and the caller's output invocation sentinel. A corrected descriptor
can retry without losing unrelated registrations or their execution eligibility.

The public runtime/process headers now require the host to preserve executable
content for the complete applicable borrow: no external mutation, incompatible
alias through another instance, or writable native mapping of the same underlying
storage; stable bytes/descriptors; stack/mark separation; and stop-and-drain before
retirement. Native address comparisons do not discover distinct mappings of the
same physical storage. Forge neither inspects all OS mappings nor protects its
private memory from arbitrary trusted native code.

### F2: independent diagnostic observation

The reviewed observer lost executable-content classification in inferred-leaf
windows and could accept a contradictory unsupported-target identity while the
caller bytes still matched. The retained oracle baseline capture compares that
exact reviewed implementation with the corrected one. It is independent-oracle
sensitivity evidence, not guest execution evidence.

`SelectedFunction` now retains an `ExecutableSection` with section identity,
file-backed bounds, raw offset, permissions and discardability for both recorded
and inferred code. `resolve_leaf_window` preserves independently checked caller
and target relationships, and inferred-window observations retain relocation
facts. The focused writable-reason validator also compares section observations
with the actual PE section table.

`validate_writable_target_failure` requires a separately specified target RVA and
recovery class. It establishes the eligible root, diagnostic-owning caller,
reachable transfer, resolved destination, target content facts and expected
stage/category/code. It does not interpret diagnostic text as writability, and a
generic unsupported-control-flow code alone does not certify the writable reason.
Wrong target, owner, opcode, site, target class, permission observation, missing
evidence and root/callee diagnostic substitution are negative controls. Actual
compiler diagnostics for direct recorded, LEA, guarded-cell, inferred-leaf and
tail targets pass through this observer. Forward table targets and direct/tail
import thunks also have actual compiler/oracle controls.

The strict reason-observation profile currently covers a recorded selected root
and either that root or an eligible recorded caller with an evidenced one-step
incoming edge from the root. Missing/deeper ownership evidence and unsupported
register-resolution shapes fail closed. Guarded-cell proof covers the existing
bounded two-level immutable-pointer chain and null guard. Mutable or loader-written
pointer cells and unrecorded non-thunk tails cannot supply the proof. Dedicated
specialized fixtures independently specify callback and other table obligations;
the strict reason observer does not claim to decode every recovery shape.

Precedence remains path-specific. Recorded direct/LEA/cell targets retain
relocation rejection before writable-code rejection. Inferred windows, tails and
specialized immutable-section gates reject incompatible content before decoding.
An invalid/ambiguous record, unmapped extent, unsupported unwind version, chained
fragment, DLL restriction or oversized function cannot be used to certify an
isolated writable target. PE-entry retains its separate whole-image startup gate.
The compiler's diagnostic ordering and public diagnostic schema did not change.

### F3: specialized gate inventory

`tests/fixtures/executable-stable-targets.s` is a dedicated fixture. Its immutable
root remains in `.text`; target instructions live in a separate executable section.
Negative variants change the target section's write permission only. They preserve
valid table, callback, import and relocation prerequisites. Existing reference
fixtures are unchanged. Positive process-artifact IR assertions establish that the
specific target/mechanism was recovered. Each negative checks the expected owner,
site/target context, incomplete recovery and preservation of a prior output file.

| Path / meaningful target roles | Existing authoritative boundary | Immutable positives | Writable negatives | Required diagnostic |
| --- | --- | --- | --- | --- |
| Count-bounded table: recorded + inferred | `GroupDiscovery::admitTableTarget` | 2 | 2 | `LIFT_INVALID_CALL_TARGET`; bounded table target outside immutable executable code |
| Sentinel table: recorded + inferred | Same | 2 | 2 | Same |
| Forward range: recorded + inferred | Same | 2 | 2 | Same |
| Persistent cursor: recorded + inferred | Same | 2 | 2 | Same |
| Initializer: recorded + inferred | `GroupDiscovery::admitCallback` | 2 | 2 | `LIFT_INVALID_CALL_TARGET`; initializer target requires immutable executable bytes |
| Termination: recorded + inferred | Same | 2 | 2 | `LIFT_INVALID_CALL_TARGET`; termination callback requires immutable executable bytes |
| Direct import thunk | `GroupDiscovery::bindImportThunk` | 1 | 1 | `LIFT_UNSUPPORTED_CONTROL_FLOW`; import thunk overlaps mutable, loader-written, relocated or recorded code |
| Tail import thunk | Earlier `validateCallee` immutable-target gate | 1 | 1 | `LIFT_UNSUPPORTED_CONTROL_FLOW`; tail jump requires immutable target code |
| Local jump-table dispatch | `JumpTableReader::targets`, validated function extent | 1 | — | Accepted within immutable validated function |
| External jump-table destination | Existing validated-function extent gate | — | — | Immutable and writable external targets both reject as destination outside validated function |

Totals are **15 admitted IR configurations, 14 isolated writable-target
rejections, and two explicit cross-function jump exclusions**. The 15 positive
execution controls are also in the existing native suite; portable IR success is
not their native execution qualification.

A jump-table destination must lie inside the validated function extent, and that
extent must map into one executable section. A separate writable destination
beside an immutable root therefore cannot currently contribute executable
behavior. The paired external-target controls establish this prerequisite
boundary; they do not pretend to reach a downstream writable-code gate. REC owns
any future expansion beyond the current function extent. TLS callbacks and SEH
handlers likewise retain their existing unsupported admission boundaries and are
not newly admitted or claimed as executed by this correction.

### Reconfirmed access-path ownership

| Dependency or access | Authoritative owner / guarantee | Applicable evidence and limit |
| --- | --- | --- |
| Selected root and recorded callee extents | REC `validateFunction` and caller recovery | WritableCode actual compiler/oracle controls; region-specific policy retained |
| Inferred leaves and return probes | REC `LeafRecovery::window` | WritableCode and inferred-window observer controls |
| Specialized targets | REC table/callback/thunk/jump owners above | Dedicated paired fixture inventory; exclusions explicit |
| Loader writes and relocation overlap | PE facts and REC extent validation | Existing relocation/loader tests plus oracle precedence controls; no new code write path |
| Code-as-data reads | Existing image planning and immutable source snapshots | Recovery/process suites; no read authority introduced |
| Static direct guest accesses | Compiler image planning and existing view ceilings | Existing lifting and memory controls; ordinary data remains mutable |
| Checked scalar access and guest copies | MEM resolution/copy permission checks | Runtime memory contract, unchanged code bytes after refused writes |
| Runtime-provider output buffers | Existing checked guest access | Runtime host-output and service suites; native service execution still requires native qualification |
| Effective page protection | MEM page state, Win32 adapter | Execute-boundary and page-state controls preserve adjacent ordinary data |
| Backing aliases | MEM shared native-range checker plus host contract | Both orders, exact/partial/byte overlap, request/live distinction and adjacency; distinct native mappings remain a host obligation |
| Stack publication and marks | MEM admission with EXEC invocation lifetime | Lent-stack conflicts, failure atomicity and unchanged output invocation |
| Artifact registration | MEM shared admission and `ProcessImage::bindRegions` | Borrowed/internal/managed controls, versions 1–8, retry after correction |
| Embedding lifetime | Host borrow; MEM registration; EXEC stop-and-drain | Public obligations and existing detach/retirement tests; arbitrary host mutation excluded |
| Retirement and detach | Existing MEM/EXEC ownership | No second lifetime or executable-content authority; native managed execution gate outstanding |

### Qualification contracts and historical integrity

The initial accepted main `b06c66c` contains 156 historical observation contracts. All remain unchanged.
The reviewed PR independently reused 13 ordinary `.exec2b2.v2` names with different
source identities. Those exact PR contract objects and their original names/digests
are retained in [parallel-contracts.json](mem-g10-executable-coherence/parallel-contracts.json),
bound to producer `9b929a77ccfb188379aaa5b3058c0a03a50f877a` and the original
associations-file digest. The canonical registry keeps accepted main's same-named
records; historical PR observations are not retagged as main observations. Its five
uniquely named managed `.memg10.v1` records also remain in the registry. This snapshot
preserves a parallel-branch identity collision; it is not a competing qualification
ledger or a source of current acceptance.

The corrected dependency assessment adds **18 `.memg10a.v1` successors: 13 ordinary
and five managed**, yielding 179 canonical records plus the 13 archived conflicting
historical states. The ordinary changes bind `caller_tables.py`, `differential.py`
and `lift_diagnostics.py`. Managed changes bind the reconciled existing evidence
reader, fixture generator and process test owner. The actual source changes, exact
old/new identities and transition reasons are in the existing
`qualification-baseline.json`; 23 form projections select successors. All 26 form
identities, semantic obligations, case inputs, definitions, observations, comparison
policies, scopes and limitations remain unchanged. The structural comparison uses
accepted main, not an assumed earlier count.

Existing BUILD source-integrity/applicability separation and `evidence_revisions`
are consumed unchanged. No historical benchmark digest, fixture, producer revision,
threshold or timeout is rewritten. Structural acceptance and historical integrity
are separate from fresh ordinary/managed execution, code-owner review and the
hosted regression gate. A previous G10 observation does not qualify G10a.

### Qualification disposition and PATCH.2

Portable controls establish the corrected production admission and observer
behavior. The retained validation capture identifies actual revisions, source and
fixture hashes, tool versions, commands, outcomes and exclusions. Canonical native
Debug/Release execution, differential configurations, Windows observations, fresh
ordinary/managed successors, the complete regression gate and full applicable
sanitizers must be evaluated for the corrected producer. Until those gates supply
applicable evidence, **implementation correction is complete for the documented
scope; applicable production qualification and merge readiness are outstanding**.

The earlier local macOS process-group `EPERM` report remains historical. This Linux
container ran all 242 `compilation_scalability_summary` unit cases successfully on
both unmodified reviewed PR and accepted main. It therefore does not independently
reproduce that sandbox failure. The old reviewed-head hosted sanitizer failure was
a 30-second summary-test timeout; that classification is not proof of the historical
`EPERM` cause. Current failures, if any, are retained with their own commands and
outputs rather than relabeled environmental.

PATCH.2's validated derived image enters the same region-specific function/process
admission and the same shared runtime backing/alias boundary as an original image.
PE-entry retains its stricter whole-image policy. PATCH needs no separate stability
tracker, writable-code rejector, alias checker, invalidation or runtime instruction
replacement. The per-artifact handoff in
[binary-transformation.md](../binary-transformation.md#10-executable-content-coherence-and-memg10)
keeps production consumption excluded until the applicable G10 native gates and
PATCH's own qualification are complete. PATCH owns transformation identity and
provenance; REC recovered code; MEM backing stability; EXEC execution lifetime;
BUILD artifact compatibility. G10 is one PATCH prerequisite, not production
transformation qualification.

## 10. Retained MEM.G10a validation

The initial published implementation producer is
[`b8b7bdb779bdffa434c987e0202d6e9d807559d5`](https://github.com/RecastIR/forge/commit/b8b7bdb779bdffa434c987e0202d6e9d807559d5).
The [command manifest](mem-g10-executable-coherence/validation-g10a.json) identifies
actual revisions, commands, tool/binary/source identities, original failures and
limitations. [Raw local capture](mem-g10-executable-coherence/local-g10a.tar.xz)
retains the before/after source maps, logs, reproduction runners, dedicated PE
fixtures, historical contract assessment and original native failure output.
The subsequent evidence commit changes no production or observation dependency.

The authenticated GitHub integration assigns new commit metadata. Its full source
tree matches local implementation `73cad497bf20f77e6bb950b0f29ef721726a5bca` exactly.
All 20 focused capture commands were executed again under the publication commit.
The broader original CTest, lint, standalone sanitizer and BUILD observations
remain unchanged inside `prepublication/local-g10a.tar.xz`; they are not relabeled
as new executions. The [local Git history bundle](mem-g10-executable-coherence/local-source-history.bundle)
preserves their actual local commits, with the two public prerequisite revisions
and standard Git import command recorded in the manifest. Existing `History`
readers can resolve those commits after import; no historical verifier is added.

This environment is Linux x86-64. Portable runtime Debug/Release builds use GCC
14.2; the core and ASan/UBSan builds use pinned LLVM 23.1.5. The supplemental
compiler is built from unchanged production CLI/core sources and pinned CLI11
2.7.2. Its receipt records every command and source/tool digest. It exercises
inspection, recovery, admission and IR emission; it is not a newly supported
native product profile or macOS execution evidence.

| Check | Actual result |
| --- | --- |
| Runtime-only Debug and Release build + CTest | 8/8 pass in each configuration at the implementation producer |
| Core Debug and Release build + complete CTest inventory | Initial runs: 49 pass, two fail, one optional Unicorn skip in each. The two failures are detailed below; focused retries pass, giving 51 passed and one skipped across each inventory |
| Toolchain-corrected `build_config` and `cpp_style` retries | 3/3 pass per configuration, including their automatic fixture prerequisite |
| Differential diagnostic oracle | 61 tests, one pre-existing skip; actual compiler writable-target class 8/8 pass |
| Fixture shape | 31/31 pass |
| Full function lifting | 27/27 pass |
| Full executable readiness | 59/59 pass |
| Process-artifact compiler contract | 16/16 pass |
| Specialized target controls | Four test methods pass: 15 admitted IR configurations, 14 isolated writable rejections, two jump exclusions |
| Qualification structural validator against accepted main | Pass; 18 source-only observation successors and 23 form projections, 26 forms unchanged |
| Independent structural review | All 156 main contracts and all 156 original PR contracts preserved; 68 unique current dependency paths match committed blobs; exact transitions pass the existing validator |
| Historical BUILD/evidence readers | Passed in the complete portable inventories; no frozen source fixture or historical producer changed |
| `compilation_scalability_summary` | All 242 cases pass independently on reviewed PR, accepted main and the corrected producer |
| `make format-check` | Pass with LLVM 23.1.5 |
| `make lint` with core-only database | Rejected missing CLI/support entries. The existing Linux probe checked 142 units; three Darwin benchmark units fail on unavailable `mach/mach.h` / `pthread/qos.h`. A fresh focused run of all five changed C++ units passes both whole and changed phases |
| Runtime ASan/UBSan | Seven focused CTest gates pass with `ASAN_OPTIONS=detect_leaks=0`; the same instrumented memory-qualification binary completes directly in 157.61 seconds without sanitizer findings |
| Complete local sanitizer gate | Outstanding: default LeakSanitizer fails its container ptrace requirement, and the memory-qualification CTest exceeds its unchanged 120-second limit. Successful direct execution does not convert that timeout into a passing gate |
| macOS native Debug/Release, differential/reference observations, fresh ordinary/managed successors, canonical lint/full sanitizer/regression gate | Require the existing workflow for the published correction; see PR #92 for the actual run and disposition. None is inferred from portable success |

The original two core CTest failures were local toolchain setup: the nested build
used RTTI against an LLVM distribution whose `llvm-config --has-rtti` reports
`NO`, and the synthetic style fixture could not find libc++ headers. The retry
supplies `CXXFLAGS=-fno-rtti` to those nested builds and installs the unchanged
libc++ headers/configuration from the same checksum-verified LLVM archive. Both
Debug and Release retries pass. No project build behavior, expectation, timeout
or threshold was changed.

`AddressSpace::admit` retains function-size (93 lines) and cognitive-complexity
(27) advisories. Keeping the ordered checks at the single transaction boundary
makes the before-publication guarantee reviewable. No diagnostic was suppressed.
Independent F1 review found and corrected the missing-internal-layout
classification edge; its regression is retained in `testInternalLayouts`.

The archived older native failure is workflow `48288360152`, job `148251529737`,
with PR head `9b929a7` but actual merge producer
`a406764e6db98b16fa4f6ec4e669e77cd6c17025`. Its 30-second BUILD summary timeout
belongs to that producer, not the corrected revision. It is not proof of the
separate historical local macOS `EPERM` cause. Full native qualification and
production merge readiness remain explicit outstanding gates.

## 11. Latest-main reconciliation and Release gate

Accepted main advanced to
`fe4ca402a2accdd678cd58b63923105f9b385267` while the first G10a native jobs were
waiting for runners. That revision merges CPU.3f and its corrections. This
integration preserves its qualification batching, campaign execution and
historical-reader changes without extending G10a's scope.

The current registry preserves all **161 contracts from that main** and all
**179 contracts from G10a publication `322e08c`** as exact objects. Their union
contains 184 objects. Five new managed `.memg10a.v2` successors bind the changed
`qualification.py` and `qualification_observations.py` dependencies, producing
**189 canonical contracts**. The 13 ordinary `.memg10a.v1` successors remain
applicable unchanged. There are still **18 active contracts and 26 unchanged
instruction forms**. The original 13 conflicting G10 historical objects remain
unchanged in their producer-bound archive.

Each managed successor changes only its identifier and source digests. Its
39-file dependency scope, manifest, definitions, inputs, observations,
configurations, comparison policy, semantic scope and limitations match both
parents. The baseline preserves every earlier transition and records exact
transitions from both parents. The existing validator accepts 41 structural
review records against new main and ten against the earlier G10a publication.
Those records request review; they are not code-owner acceptance or fresh
execution qualification. Prior captures keep their actual producer identities.

The final evidence audit also found that `native_executable` was required in Dev
and Sanitize but absent from the standard Release selection. The existing
`RELEASE_REQUIRED` list now includes it, so the combined presets allocation runs
seven required CTests and reaches the 15 specialized positive configurations in
Release too. The same validator rejects missing, duplicate, skipped, failed,
errored or unrun results. The launcher and rejection controls cover the added
requirement. No workflow, timeout, retry budget or additional runner allocation
was introduced. These selection/test files are outside the current observation
contracts' explicit source maps and require no further successor.

The initial [Forge CI #503](https://github.com/RecastIR/forge/actions/runs/48336240408)
used PR head `322e08c` and actual merge producer
`b3f8ff68c04ca3450e40aa3fe7114b75187a0726`. Its Linux structural, historical BUILD
and formatting checks, Windows fixture/reference prerequisites and Wine
prerequisites passed. Linux static analysis was not assigned in that run; its
success does not establish macOS lint. At the retained December 9, 2026,
15:38:10 UTC observation, all three macOS jobs were queued without an assigned
runner or executed step. No native qualification is attributed to that run.
The latest source requires its own applicable existing-workflow observations;
the PR remains unmerged until the required gates and review are complete.

### Fresh reconciled-producer capture

The reconciled source producer is
[`1d4d111ac1f0c66ffd9e9194a75b343be5f05d48`](https://github.com/RecastIR/forge/commit/1d4d111ac1f0c66ffd9e9194a75b343be5f05d48).
Its full tree is `3921976859eaa48c127bf6eeec0b3b195c6410e9`, with the earlier PR
publication and accepted CPU.3f main as its two parents. The additional
[raw capture](mem-g10-executable-coherence/reconciled-g10a.tar.xz) and the
`latest_reconciliation` section of the existing command manifest retain its own
commands, logs, 807 stable before/after source hashes and 17 generated PE fixtures.
The original local archive, source bundle and observations remain unchanged.

All **33 primary capture commands succeeded**. Command success does not imply
that every optional test case executed:

| Reconciled-producer check | Executed result and exclusions |
| --- | --- |
| Runtime-only Debug and Release build/CTest | 8/8 pass each |
| Complete core Debug and Release build/CTest | 51 pass and one optional Unicorn reset skip in each 52-test inventory; no failed test, including nested build and style checks |
| Runtime ASan/UBSan focused gate | Seven pass with `detect_leaks=0`; the full-gate limitations in section 10 remain unchanged |
| Diagnostic and actual compiler controls | 60 diagnostic tests pass, one existing skip; all eight WritableCode methods, 31 fixture-shape tests, 27 full function tests, 59 readiness tests and 16 process-artifact tests pass |
| Specialized admission | Four methods pass, retaining the 15 positive / 14 writable-negative / two excluded-target inventory |
| Release selection controls | 54/54 pass |
| Qualification unit and scalability | 76/76 and 10/10 pass; the structural validator accepts the latest-main reconciliation |
| Qualification evidence | 64 pass, one optional reference test skipped |
| CPU campaign generation/execution and preparation | 30 pass with two optional Unicorn skips; 14/14 preparation controls pass |
| Exact latest-main BUILD summary baseline | 242/242 pass at `fe4ca402`; the corrected summary suite also passes in both complete CTest inventories |
| `make format-check` | Pass |

Two additional capture-dependent CPU mutation commands initially skipped all 36
and 24 cases because no capture arguments were supplied. These are not counted
as exercised controls. A later attempt to apply the current mutation test directly
to the original CPU smoke capture rejected its older definition/source identity
before the intended mutations. That invocation and its failures remain recorded;
historical replay uses the existing producer-bound reader instead. No captured
identity, source digest or expected result is changed to make old observations
applicable to the current producer.

The bounded producer-bound replay subsequently validates the original smoke
capture and all four CPU.3f correction captures. The complete captures pass with
288 comparisons in each available supplemental reference/target stream. The
`no-producer`, `no-unicorn` and `no-as` captures retain valid integrity and their
expected incomplete exit status. Every capture still reports native qualification
incomplete and is ineligible to qualify the current G10a producer.

The original smoke replay uses reader `d67642a` and capture producer `7d570cc`.
The correction replays use the original source checkout at actual reader
`ed33a7d875b29d16221fd8e638e5eee9e2c69145`, whose 120 declared source hashes match
recorded producer `d67642a08fc96f41e4bb03271de1d2c29aa19029`. Those identities
remain separate. Initial replay setup failures from a Git-less archive and a
relocated checkout remain in the capture: the reader requires the Git source
inventory and, while original build files remain available, their recorded source
directory. Using the original unchanged checkout satisfies those existing checks;
no source inspection or applicability validation was disabled.

## 12. Pipeline correction after Forge CI #505

The second attempt of [Forge CI #505](https://github.com/RecastIR/forge/actions/runs/48345571786)
at PR head `0f2bf7a74b7545693cd9a8173e4ef571eba6b87c` exposed independent test
infrastructure and fixture failures. Its failed and cancelled outcomes remain
historical evidence; they do not qualify the corrected source.

| Observed failure | Correction and retained boundary |
| --- | --- |
| `guest_indirect` could not validate the existing `call r16` unsupported diagnostic | The independent disassembly observer recognizes architectural register names through R31. It still requires the reachable RIP-relative producer and validates its target. Production APX-register execution remains unsupported. A portable regression reproduces the former parser failure; the actual compiler integration also rejects a tampered reported target. |
| `compilation_scalability_summary` timed out and reported a failing nested-timeout control | The summary runs exclusively within CTest under its unchanged 30-second watchdog. Darwin cleanup uses a bounded query of the still-owned process group to avoid signalling an already-exited sole leader; unknown membership, live descendants and real signal failures retain the strict cleanup path. The [BUILD correction](compilation-validation-reliability.md#pr-92-pipeline-correction-darwin-retirement-and-ctest-scheduling) records the ownership, source evidence and timing limits. |
| Windows `test_failed_dump_leaves_no_file` unexpectedly wrote a valid dump | The negative test now supplies a real read-only destination handle to DbgHelp. This forces the intended write failure while retaining real native execution and checks both failed-file cleanup and preservation of the existing file. Portable controls also check cleanup after partial writes. |
| Wine provider-pair checks derived an incorrect application base | The fixture now reports `forge_process_entry`, matching the PE process-entry RVA used by the reference observer. Its shape oracle and a mutation regression reject the former original-function-entry address. Expected reference behavior and comparison requirements are unchanged. |

The exact failed-run provider artifact confirms a process-entry RVA of `0x11a8`
and an original-function RVA of `0x1000`. Reporting `0x140001000` while subtracting
`0x11a8` produced the incorrect base `0x13ffffe58`; the loader independently
reported `0x140000000`. This is a fixture-observation mismatch, not a production
relocation change. The old artifact and observations remain unchanged.

### Observation-contract reassessment

All 189 canonical contracts at the previous PR head and all 161 contracts from
accepted main `fe4ca402` are retained as exact objects. Eighteen `.memg10ci.v1`
successors produce 207 canonical contracts with 18 active selections. Their
only changes are identifiers and source digests: `tests/CMakeLists.txt` for all
18, the independent `build.py` observer for the 13 ordinary contracts, and
`tests/fixtures/provider_pair.py` for the five managed contracts. Source scopes,
case definitions, inputs, observations, policies, required configurations and
limitations remain unchanged. The original separately retained conflicting
historical objects are also unchanged.

An independent structural review verified all 68 active dependency paths,
preservation of all 26 form semantics, every earlier transition, and the exact
23 form plus 18 observation transitions from both accepted main and the prior
PR head. The existing validator accepts both baselines. These records request
review and fresh execution; they do not assert maintainer approval or native
qualification.

### Validation and remaining execution

Linux checks pass: 32 fixture-shape tests; 60 diagnostic/consumer tests with one
pre-existing skip; 76 qualification tests; ten qualification-scalability tests;
22 provider-reference tests; and 48 lifecycle tests with five native-Windows
skips. The corrected BUILD summary passes all 246 controls, including the
profiler's real local worker lifecycle and the new Darwin decision-path controls.
The nested profile run completes those 246 controls in 8.600 seconds under the
unchanged 30-second limit. Independent review found no blocking issue in the
parser, Windows failure control, Darwin ownership changes or successor records.

This checkout has no CMake or LLVM toolchain. `make format-check` cannot run
without CMake; `make lint` requires the provisioned lint preset. Actual LLVM
fixture regeneration, native `guest_indirect`, Windows DbgHelp, Wine execution,
Darwin process-group queries, full sanitizers and the aggregate regression gate
therefore require the corrected existing workflow. No hosted allocation, retry
budget, reference expectation, timeout or required test was removed or relaxed.

Memory/resource review preserves the unreaped leader's ownership through all
destructive signals and permits only nondestructive group probes after reaping.
The Windows test borrows its protected-file handle while its context remains
open; the minidump implementation owns and closes its separate attempted output,
and the test closes the process handle in `finally`. Linux controls verify the
failure paths; platform execution remains a separate required observation.

## 13. Sanitize test-fixture follow-up after Forge CI #506

[Forge CI #506's sanitizer job](https://github.com/RecastIR/forge/actions/runs/48387392022/job/148603739831)
completed 75 of 76 CTests successfully at PR head `29c15f4`, actual merge
producer `7d4e21de91be9860ef3cfb46b3c86da8ec0f35c7`. The only failed CTest was
the compilation summary. Its four Python failures came from test cleanup
repeating a named-FIFO EOF observation that each test body had already
completed successfully. The suite finished within its 30-second watchdog;
the log contains no ASan/UBSan finding. `guest_indirect` and
`native_executable` passed in this producer's CTest inventory, but the failed
native action and skipped downstream comparisons do not qualify the full PR.

The [BUILD follow-up](compilation-validation-reliability.md#pr-92-sanitizer-follow-up-fifo-retirement-observation)
records the pinned Apple source, exact failed artifact and fixture correction.
Only the test helper retains the already-proven EOF observation; production
ownership and cleanup behavior are unchanged. Observation-contract dependency
maps do not include this helper, so the 207 canonical contracts and 18 active
selections from the preceding correction remain unchanged. No prior evidence
or qualification result is relabeled. Native verification of the corrected
fixture and the complete existing workflow remain required.
