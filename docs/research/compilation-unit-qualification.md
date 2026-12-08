# BUILD.2 qualification plan

The native mechanism precursor is qualified separately by [BUILD.1-V](compilation-units/README.md).
Its complete O0/O2 inventory, producer/artifact binding and independent replay do not
qualify any translated-execution or guest-state row in this document.

## Scope and claim discipline

This is the **proposed acceptance plan** for serial partitioned AOT following
[BUILD.1](compilation-unit-architecture.md). It records no completed
partitioned Forge execution. Existing source/test anchors establish available
scenarios and observation machinery, not newly run evidence. The
[isolated LLVM probe](compilation-units/README.md) has a different and narrower
mechanism claim.

Qualification must establish actual translated guest behavior on native macOS
ARM64, using the current admitted Windows x64 profile. The production selectors
and recovery still own admission. CPU-QD1–CPU-QD12 and CPU-D9 retain their
authority over instruction claims; BUILD claims only the declared partition
transformation observations. No instruction support is expanded here.
[Instruction qualification](../instruction-qualification.md)

### Comparison design

For every applicable positive case, retain the following separately:

1. Immutable fixture bytes, toolchain/source identity, root/entry mode, guest
   base and input vectors, with the owning expected-observation contract.
2. A pre-migration monolithic baseline at a pinned source/toolchain revision,
   where needed to detect migration regressions. This is a historical control,
   not a permanent second production compiler.
3. The new pipeline's **one-unit plan** and at least one forced **multiple-unit
   plan** that actually puts the claimed call/state boundary across objects.
   Retain membership and native symbols so a supposed cross-unit case cannot
   pass after accidentally putting both bodies in one unit.
4. Native execution of each generated artifact and the applicable independent
   guest reference. Use the existing Wine/native Windows reference owner for
   platform behavior and the CPU-approved independent reference for a bounded
   integer observation. Equal new/old Forge results alone cannot establish
   guest correctness. For Forge-specific admission or safety refusals, use
   the independently specified accepted profile contract and its existing
   expected-observation tests: Windows is not an oracle for Forge's protected
   return, opaque-origin or unsupported-execution policy.
5. Unmodified raw streams, return/status/fault records and declared architectural
   observations, plus the comparison policy. A result can be insufficient or
   unavailable even if the observed scalar value matches.

Plan variants include one-unit, one-body units and at least two sorted-packing
budgets when those produce different memberships. Force ordinary recursive
edges and an admitted nonrecursive tail chain across object boundaries.
Do not require a currently rejected recursive-tail program to run.

### Optimization and producer identity

Evaluate production native **O0** and **O2** independently.
At the audited source, native O0 omits the IR optimization stage and uses llc
-O0; native O2 runs opt with default<O2> and verification, then llc -O2.
Record the exact commands, target/data layout/CPU features, relocation model,
LLVM executable hashes and versions, runtime/startup archives, Apple linker,
SDK and host. Do not label a legacy harness's unoptimized IR with default llc
code generation as production O0 without recording that difference.
[emitObject](../../compiler/src/output/executable.cpp) ·
[Existing harness IR variants](../../tests/integration/native_inputs.py)

For each configuration independently, record verification, optimization, object
emission, assembly validation, native linking, execution and comparison.
A missing O2 result is not covered by an O0 pass. A reference failure is not a
target semantic mismatch or a successful skip. Reference capture should remain
independent of target translation success where the owning CPU.3c
infrastructure permits it; missing infrastructure remains explicit.
Known CI.4 reference failures do not authorize changing expected observations,
timeouts or regression gates.

## 1. Positive translated-execution matrix

Every row below is **unqualified for partitioned execution** at BUILD.1.
“Current” describes the existing admitted behavior or tests that BUILD.2 can
reuse. “Deferred” means the guest capability or required observation does not
exist and may not be represented as passing.

| ID / scenario | Current scope and reusable source | Required partition observation and gate |
| --- | --- | --- |
| **BUILD2-Q01 — One unit** | Current function/managed generation and publication; [lift contracts](../../tests/unit/lift.cpp), [native tests](../../tests/integration/test_native.py), [executable tests](../../tests/integration/test_executable.py) | Same admitted roots, readiness/unsupported classification and defined guest observations under the new one-unit plan; preserve function-entry APIs and IR/object/executable output meaning. No layout or initialization regression from support extraction. |
| **BUILD2-Q02 — Multiple units** | Native object publication exists; multi-unit assembly does not | Verify membership, separate object identities, exact definition ownership and final linkage, then execute an admitted fixture. Successful linking alone is insufficient. |
| **BUILD2-Q03 — Direct calls** | Current direct call recovery and shared body context; [stack tests](../../tests/integration/test_stack.py) and [differential cases](../../tests/differential/cases.json) | Force caller/callee into different objects; observe arguments, returned value and applicable live state. Inspect a direct symbol relocation/call rather than a new runtime address lookup. |
| **BUILD2-Q04 — Ordinary recursion** | Current recursive CALL bodies; recursive differential fixture and recovery tests | Split a bounded recursive cycle, use terminating inputs, compare frame/return behavior and result. Record native-stack limits separately; bounded recursion does not qualify arbitrarily deep execution. |
| **BUILD2-Q05 — Tail transfers** | Current eligible nonrecursive cross-function direct tails and import tails; [program restriction](../program-architecture.md#direct-tail-transfers), stack test_tail_continuation, process test_tail_transfers, executable test_nonnull_tail_registration/test_null_registration_and_wrapper_diagnostics | Put each admitted tail destination in a different object. Preserve original frame/return slot, live state and ceiling, with the current tail instruction RVA as recovery-defined incoming registration provenance. Include a split tail into a forwarded-registration wrapper and a wrong-origin guard. Verify musttail legality/native tail branch plus guest observations; existing recursive-tail refusal remains. |
| **BUILD2-Q06 — Shared writable image** | Current repeated writable-image observations and process isolation; [image tests](../../tests/integration/test_image.py), executable test_same_artifact_in_two_processes | Write in unit A and read/alias in B, repeat calls without reset, then run a second process occurrence that starts from its own initial bytes. Count one canonical logical image/backing owner; cover relocation and zero tails. |
| **BUILD2-Q07 — Registers and flags** | Current partial-register/origin/flag handling and bounded CPU observations; [qualification associations](../instruction-qualification.md#initial-bounded-associations), stack test_call_implicit_state | Exercise live caller state, callee-preserved flags, CF-dependent sequence, partial-register definitions and nonvolatile save/restore across a unit call. Use actual observations/masks from CPU's owner. Full state certification is deferred where CPU.3c/other observers are absent. |
| **BUILD2-Q08 — Guest stack** | Current nested frame, return-address read/protection, rebasing and stack aliases; stack test_nested_call_boundaries/test_rebased_call_return_address/test_return_slot_integrity | Cross-unit callee reads caller home/argument space; preserve guest RSP and expected frame identity; show invalid RSP, protected return overwrite and failed nonvolatile restoration retain their current fault behavior. |
| **BUILD2-Q09 — Runtime services** | Current catalogue, typed service ABI and managed result handling; [service tests](../../tests/integration/test_service_abi.py), [process tests](../../tests/integration/test_process.py) | Call admitted scalar/buffer/terminal services from different units against one process state. Observe last-error/errno where required, buffers and partial effects, pending outcome and no continuation after terminal publication. No new service support. |
| **BUILD2-Q10 — Admitted indirect transfers** | Current resolved register call, bounded table calls and local jump tables; [indirect tests](../../tests/integration/test_indirect.py), [jump tests](../../tests/integration/test_jump.py), executable bounded/forward/cursor tests | Put possible callee targets in different objects; compare live full guest VAs and registration/evidence identities; retain zero/null/changed target, bounds and mismatch behavior. A local jump table remains in its body; no invented inter-body admission. |
| **BUILD2-Q11 — Callbacks** | Current initializer and retained termination callbacks; executable test_initializer_order_rebasing_and_isolation/test_initializer_outcomes/test_termination_callback_guards | Put callback and registering/calling bodies in different units. Observe order, registration origin, rebased guest address, protected continuation, normal and terminal outcomes, and no callback after terminal publication. Foreign-thread/unknown targets remain unsupported. |
| **BUILD2-Q12 — Guest faults and effects** | Current managed terminal effects; [EXEC.2a](managed-fault-effect-qualification.md), process test_store_then_faulting_load/test_repeated_store_partial_fault | Complete a write in A, call B and fault; earlier writes survive, later sentinel is absent, result kind/address/access/reason remain correct and invocation retires. Reuse live/private observers only within their documented lifetime; no retry/resume claim. |
| **BUILD2-Q13 — Different partition plans** | New transformation dimension; same admitted fixture and contract | All actually distinct plans match their independent reference for each declared observation/configuration. Semantic snapshot/root/profile stays fixed while membership changes. Deterministic reruns reproduce memberships despite input container enumeration. |
| **BUILD2-Q14 — Recovery/proof reconstruction** | Caller-sensitive proof revocation, address/spill invalidation and callbacks; executable test_impossible_branch_dependency_becomes_reachable/test_call_inputs_from_unpublished_caller; image test_spill_invalidation_and_widening | Destroy original recovery/analysis owners before unit reconstruction; retain identical admitted closure and selected image dependencies. A new caller that revokes a branch proof must change/reject affected summaries and cannot reuse an old unit silently. |
| **BUILD2-Q15 — Startup and image support** | Current entry admission, eager import gate, process/primary-thread initialization, dynamic TLS subset; [runtime architecture](../runtime-architecture.md) | One entry/support initialization with complete imports and callback targets, correct repeated-process isolation and failure cleanup. Dynamic TLS does not imply PE static TLS callback support. Multi-image startup is an RTP gate, not this row's implicit scope. |

A numeric register result can be part of Q07 but is not a substitute for every
promised preserved bit or flag. A native trace can establish the transfer
mechanism but cannot independently prove the guest stack contract. Keep the
claimed observation scope narrow when the available harness sees less.

### Deferred capability rows

Guest SEH/C++ dispatch, complete guest context capture, unwind through arbitrary
guest frames, nonlocal jumps, suspension/resumption, foreign-thread callbacks,
same-process concurrent guest execution, additional guest images/providers and
additional guest/host platforms remain with their owning tracks. BUILD.2
preserves their current admission refusals. Native unwind tables, thread-safe
compiler workers or an LLVM tail-call success do not qualify them.

## 2. Assembly, resource and publication negative controls

These controls use valid positive inputs first, then make one named mutation.
Retain the original and altered inputs, exact error stage/code and unchanged
destination. A test that fails earlier for an unrelated reason does not
establish the intended validation.

| ID / mutation | Required outcome |
| --- | --- |
| **BUILD2-N01 — Missing required unit** | Reject the manifest before publication, even if linker dead stripping would hide the missing symbol. No completed application record. |
| **BUILD2-N02 — Duplicate body ownership** | Reject duplicate ownership even with byte-identical bodies or weak/coalescible symbols. Do not choose one based on object order. |
| **BUILD2-N03 — Mixed semantic snapshots** | Two individually valid, linkable units from incompatible root/proof epochs are rejected. An identical body sequence or invocation layout is insufficient. |
| **BUILD2-N04 — Incompatible execution ABI** | Reject different context layouts, field/definedness meanings, signatures, calling conventions or ABI attributes, including cases using identical opaque pointer types/symbol names. |
| **BUILD2-N05 — Runtime/service mismatch** | Reject incompatible runtime ABI, required service signature/effects or startup/support identity before publication. Matching native arity alone is insufficient. |
| **BUILD2-N06 — Native target mismatch** | Reject different triple/data layout/CPU features/object kind or incompatible selected compilation configuration. Positive object parsing does not make the configuration compatible. |
| **BUILD2-N07 — Missing or duplicate shared support** | Reject missing image descriptors/initializers/callback roots or duplicate logical ownership. Include two otherwise valid support objects for the same artifact image role. |
| **BUILD2-N08 — Contradictory image identity** | Reject units referring to different source bytes, relocation/base assumptions or image slots under the same declared plan. Do not infer identity from a filename. |
| **BUILD2-N09 — Invalid/incomplete native object** | Truncated object, wrong header, changed bytes with stale receipt, unknown schema and incomplete completion record are rejected. A nonempty file is not completed work. |
| **BUILD2-N10 — Unresolved dependency** | Preserve native unresolved-symbol rejection and independently reject missing required guest/callback/service dependencies in the manifest, including otherwise linkable cases. |
| **BUILD2-N11 — Failed unit compilation** | Retain stage-specific failure/timeout/unsupported-resource evidence; stop dependent assembly. Existing destination remains unchanged. No successful placeholder unit or silent optimization downgrade. |
| **BUILD2-N12 — Oversized admissible body** | Explicit resource-policy result with measured features and selected thresholds; no instruction splitting, admission relaxation or silent hard-limit overflow. A caller-selected singleton policy changes only declared soft targets. |
| **BUILD2-N13 — Cost underestimate/resource exhaustion** | Reduce future concurrency or use a permitted plan change; a failed current job remains failed. Preserve complete work only under the applicable staging policy. Resource pressure cannot change guest validation. |
| **BUILD2-N14 — Native link or final inspection failure** | Existing destination is preserved; incomplete candidate/manifest is not published; ordinary cleanup releases staging resources. |
| **BUILD2-N15 — Publication alias and replacement failure** | Preserve current hard-link/symlink/captured-file/original-directory-entry checks, including a replaced source path and changed working directory. Write/close/rename failure leaves prior output intact. |
| **BUILD2-N16 — Reconstruction/proof inconsistency** | Changed decoded extents, unknown effect, missing negative dependency, revoked origin or unfinished convergence prevents unit success. A decode mismatch never authorizes new recovery. |
| **BUILD2-N17 — Partition-order perturbation** | Reorder input enumeration without changing identities/configuration: the canonical plan remains identical. A policy/version or membership change produces a distinct plan identity. |
| **BUILD2-N18 — Crash/interruption frontier** | For BUILD.2, an interrupted stage is incomplete and cannot be published. Do not claim durable reuse. BUILD.3 adds process-kill/restart, completion-record ordering, stale products, concurrent writers and durable-resume tests. |

N01–N10 require a Forge manifest validator; the handcrafted LLVM probe cannot
qualify them by observing a linker error. N12 and N13 are resource outcomes,
not new guest unsupported categories. A resource policy can reject an otherwise
semantically admissible compilation while reporting that distinction.

## 3. Initial comparison measurements

Measure the same pinned inputs across one-unit and actually different
multi-unit plans, serially first. Report attempted, admitted, emitted,
assembled, executed and compared counts separately. Reuse BUILD.0 profiling
and its qualified resource-observer concepts without repeating the full
scalability matrix or rewriting historical producers.
[Measurement contract](compilation-scalability.md#resource-accounting)

| Measurement | Required definition and interpretation |
| --- | --- |
| Compilation wall time | Admission through completed publication, plus separate recovery/analysis/summary/plan/support/unit/backend/link phases; include tool startup and staging. Record timeouts and incomplete stages. |
| Peak compiler resource consumption | Parent high-water and sampled process-group RSS remain distinct. Record sample frequency/coverage, process membership, teardown and overhead. No sum of unrelated lifetime peaks. |
| Global analysis retention | Record owner-lifetime boundaries and retained counts/bytes where instrumented: snapshot, catalogue, decoded/CFG, effects and summaries. RSS difference alone cannot attribute an allocation. |
| Per-unit working set | Membership/features, local decode/emission/optimization/backend observations, retained parent overlap and actual release point. A small module is not an end-to-end bound. |
| Unit count and shape | Body/instruction/block/edge/call-target counts, policy/threshold identity, oversize cases and cross-unit edges. Catalogue size is separate from recovered instructions. |
| Temporary disk | Observed peak live staging bytes and counts across IR, bitcode, objects, diagnostics and candidate output; retained versus cleaned products. Include support and old destination coexistence. |
| Object/final size | Total object bytes, support bytes, relocation/symbol counts where available and final executable size; do not infer RSS from file size. |
| Runtime overhead | Same guest workload and observations, warmed/repeated calls with declared timing boundaries; distinguish invocation overhead, lost inlining and native link layout. Report noise and whether a meaningful effect is distinguishable. |
| Guest semantic equivalence | Per-case/per-plan/per-optimization independent comparison outcomes and observation scope. A performance sample from a semantic failure is not a successful compilation-performance result. |

Choose small direct, recursive, tail, state and callback fixtures before
increasing graph size. Include at least a wide and a dense shape when comparing
resource estimates; no fitted instruction-only constant can stand in for the
missing topology. Repetitions and distributions should reflect actual runtime
and instrumentation cost. Preserve single-trial and cutoff-limited results as
such rather than manufacturing confidence intervals.

**No numerical performance acceptance threshold is established by BUILD.1.**
Correctness, complete assembly, deterministic planning, explicit failure and
truthful accounting are acceptance gates. Measurements establish the baseline
for later resource policies; they do not promise speedups or a peak-memory
ceiling.

## 4. Integration and completion sequence

1. **BUILD.1a–1d:** apply relevant one-unit, ownership, ABI, support and current
   publication regressions to each small refactor. Use sanitizers where an
   actual lifetime/access change is exercised. Verify failure cleanup and
   borrowed storage after owner destruction rather than only happy paths.
2. **BUILD.2a:** validate deterministic plans and manifests using focused
   contract tests. Include linkable semantic incompatibility cases.
3. **BUILD.2b:** complete the native mechanism precursor and actual serial
   object path. Introduce a small translated direct-call case first, then
   recursive/tail/shared state and lifecycle cases as the implementations land.
4. **BUILD.2c:** close every currently applicable positive/negative row, compare
   distinct plans at each supported optimization level, retain reference and
   observation gaps explicitly, and record the initial resource/runtime series.

The existing differential suite, CPU association/receipt owners and native
integration harnesses remain the authoritative test infrastructure. Extend
them for the new plan dimension without duplicating expected values or creating
a second qualification database. Broader state observation belongs to CPU/EXEC;
BUILD should request the precise missing consumer rather than write a competing
CPU state model.

Ordinary PR checks stay focused on the changed slice and existing required
gates. Native research capture can use an explicitly selected research run;
BUILD.1 adds no ordinary CI allocation. A reference-capture failure owned by
CI.4 stays visible and separate from a new compiler failure.

BUILD.2 completion requires actual translated native execution for the
currently admitted cases in scope, matching the applicable independent guest
reference or accepted Forge-profile policy oracle, plus every
assembly/publication rejection. A deferred feature is
excluded by an explicit maintained admission boundary, not counted as passed.
Any claimed architectural effect whose required observer remains unavailable
is still unqualified. If that effect is necessary to assert preservation of
the new cross-unit contract, the corresponding implementation acceptance stays
blocked until that observation exists.
